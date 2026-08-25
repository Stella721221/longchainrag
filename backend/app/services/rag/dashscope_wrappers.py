"""阿里云百炼（DashScope）的 LangChain 1.x 薄封装。

官方 langchain-dashscope 包已停更（2024-07），langchain-community 逐步 sunset，
因此直接基于活跃维护的 dashscope SDK 自写三个兼容组件：
- DashScopeEmbeddings：text-embedding-v3，支持 dimension/批量/重试
- DashScopeChat：qwen-plus，支持同步生成与流式（incremental_output）
- rerank_documents：gte-rerank 重排序

同步 SDK 调用统一通过 asyncio.to_thread / run_in_executor 桥接，保证事件循环零阻塞。
"""
import asyncio
import logging
from typing import Any, Iterator, List, Optional

import dashscope
import requests
from dashscope import Generation, TextEmbedding, TextReRank
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from pydantic import BaseModel, Field, SecretStr
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from ...config import settings

logger = logging.getLogger(__name__)


class DashScopeAPIError(RuntimeError):
    """百炼 API 返回错误状态码（限流/超时等可重试错误）。"""


def _ensure_api_key() -> None:
    if not settings.dashscope_api_key:
        raise RuntimeError(
            "未配置 DASHSCOPE_API_KEY，请在 backend/.env 中填写百炼平台 API Key"
        )
    dashscope.api_key = settings.dashscope_api_key


# API 错误码 + 网络超时/连接错误都重试（应对到百炼的网络不稳定）
_RETRY = retry(
    retry=retry_if_exception_type(
        (DashScopeAPIError, requests.Timeout, requests.ConnectionError)
    ),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=0.5, min=0.5, max=8),
    reraise=True,
)


class DashScopeEmbeddings(BaseModel, Embeddings):
    """百炼 text-embedding-v3 向量化（默认 1024 维）。"""

    model: str = settings.embedding_model
    dimension: int = settings.embedding_dim
    batch_size: int = settings.embedding_batch_size
    api_key: Optional[SecretStr] = None

    @_RETRY
    def _call_batch(self, texts: List[str], text_type: str) -> List[List[float]]:
        _ensure_api_key()
        resp = TextEmbedding.call(
            model=self.model,
            input=texts,
            dimension=self.dimension,
            text_type=text_type,
            request_timeout=settings.dashscope_timeout,
        )
        if resp.status_code != 200:
            raise DashScopeAPIError(
                f"Embedding API 错误 {resp.status_code}: {getattr(resp, 'message', '')}"
            )
        return [item["embedding"] for item in resp.output["embeddings"]]

    def _call(self, texts: List[str], text_type: str) -> List[List[float]]:
        out: List[List[float]] = []
        for i in range(0, len(texts), self.batch_size):
            out.extend(self._call_batch(texts[i : i + self.batch_size], text_type))
        return out

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return self._call(texts, "document")

    def embed_query(self, text: str) -> List[float]:
        return self._call([text], "query")[0]

    async def aembed_documents(self, texts: List[str]) -> List[List[float]]:
        return await asyncio.to_thread(self.embed_documents, texts)

    async def aembed_query(self, text: str) -> List[float]:
        return await asyncio.to_thread(self.embed_query, text)


class DashScopeChat(BaseChatModel):
    """百炼 qwen-plus 对话模型（支持流式增量输出）。"""

    model: str = settings.llm_model
    temperature: float = 0.3
    max_tokens: Optional[int] = 2000
    api_key: Optional[SecretStr] = None

    @property
    def _llm_type(self) -> str:
        return "dashscope-chat"

    def _convert_messages(self, messages: List[BaseMessage]) -> List[dict]:
        converted: List[dict] = []
        for m in messages:
            content = m.content
            if isinstance(content, list):
                content = "".join(
                    b.get("text", "")
                    for b in content
                    if isinstance(b, dict) and b.get("type") == "text"
                )
            role = {"human": "user", "ai": "assistant", "system": "system"}.get(
                m.type, "user"
            )
            if role == "system":
                converted.insert(0, {"role": "system", "content": content})
            else:
                converted.append({"role": role, "content": content})
        return converted

    @_RETRY
    def _call_generation(self, messages: List[dict], **kwargs) -> Any:
        _ensure_api_key()
        return Generation.call(
            model=self.model,
            messages=messages,
            result_format="message",
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            request_timeout=settings.dashscope_timeout,
            **kwargs,
        )

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        resp = self._call_generation(self._convert_messages(messages))
        if resp.status_code != 200:
            raise DashScopeAPIError(
                f"LLM API 错误 {resp.status_code}: {getattr(resp, 'message', '')}"
            )
        content = resp.output.choices[0].message.content
        usage = getattr(resp, "usage", None)
        return ChatResult(
            generations=[ChatGeneration(message=AIMessage(content=content))],
            llm_output={
                "usage": {
                    "input_tokens": getattr(usage, "input_tokens", None),
                    "output_tokens": getattr(usage, "output_tokens", None),
                }
                if usage
                else None
            },
        )

    def _stream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        converted = self._convert_messages(messages)
        last_exc: Exception | None = None
        for _attempt in range(2):
            yielded_any = False
            try:
                responses = self._call_generation(
                    converted, incremental_output=True, stream=True
                )
                for resp in responses:
                    if resp.status_code != 200:
                        raise DashScopeAPIError(
                            f"LLM 流式 API 错误 {resp.status_code}: {getattr(resp, 'message', '')}"
                        )
                    delta = resp.output.choices[0].message.content
                    if delta:
                        yielded_any = True
                        chunk = ChatGenerationChunk(message=AIMessageChunk(content=delta))
                        if run_manager is not None:
                            run_manager.on_llm_new_token(delta, chunk=chunk)
                        yield chunk
                return
            except (requests.Timeout, requests.ConnectionError) as exc:
                # 首 token 前网络失败重试一次；已有产出则直接抛出（避免重复内容）
                last_exc = exc
                if yielded_any:
                    raise
        if last_exc is not None:
            raise last_exc


def rerank_documents(
    query: str, documents: List[str], top_n: Optional[int] = None
) -> List[tuple[int, float]]:
    """gte-rerank 重排序，返回 [(文档下标, 相关度得分)] 按得分降序。"""
    if not documents:
        return []
    top_n = top_n or settings.rerank_top_n
    top_n = max(1, min(top_n, len(documents)))

    @_RETRY
    def _call() -> Any:
        _ensure_api_key()
        return TextReRank.call(
            model=settings.rerank_model,
            query=query,
            documents=documents,
            top_n=top_n,
            return_documents=False,
            request_timeout=settings.dashscope_timeout,
        )

    resp = _call()
    if resp.status_code != 200:
        raise DashScopeAPIError(
            f"Rerank API 错误 {resp.status_code}: {getattr(resp, 'message', '')}"
        )
    results = []
    for r in resp.output["results"]:
        results.append((int(r["index"]), float(r["relevance_score"])))
    results.sort(key=lambda x: x[1], reverse=True)
    return results


async def astream_chat(chat: BaseChatModel, messages: List[BaseMessage]):
    """把同步流式生成桥接为异步迭代器（线程生产、队列消费）。

    注意：loop 必须在主事件循环内通过 get_running_loop() 获取后传入工作线程，
    在工作线程内调用 asyncio.get_event_loop() 在 Python 3.10+ 会抛 RuntimeError。
    """
    queue: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def _producer() -> None:
        try:
            for chunk in chat.stream(messages):
                text = chunk.content if hasattr(chunk, "content") else str(chunk)
                if text:
                    loop.call_soon_threadsafe(queue.put_nowait, ("delta", str(text)))
            loop.call_soon_threadsafe(queue.put_nowait, ("done", None))
        except Exception as exc:  # noqa: BLE001 - 转发给消费端
            loop.call_soon_threadsafe(queue.put_nowait, ("error", exc))

    task = loop.run_in_executor(None, _producer)
    try:
        while True:
            kind, value = await queue.get()
            if kind == "delta":
                yield value
            elif kind == "error":
                raise value
            else:
                break
    finally:
        if not task.done():
            task.cancel()
