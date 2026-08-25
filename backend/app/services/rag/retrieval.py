"""检索三级漏斗：查询改写（仅多轮）→ 向量召回 MMR → gte-rerank 重排 + 阈值过滤。

- 查询改写结果按 hash 入进程内 LRU（TTL 1h），同问题秒回
- 重排后全部低于阈值 → 返回空列表，由上层输出"知识库中未找到相关内容"
"""
import asyncio
import hashlib
import logging
import time
from dataclasses import dataclass

from langchain_core.messages import HumanMessage, SystemMessage

from ...config import settings
from .dashscope_wrappers import DashScopeChat, DashScopeEmbeddings, rerank_documents
from .vectorstore import get_count, get_vectorstore

REWRITE_SYSTEM = (
    "你是搜索查询改写助手。根据对话历史，把用户当前问题改写为一个独立、完整、"
    "适合在商品知识库中检索的查询。只输出改写后的查询，不要任何解释。"
)

_rewrite_cache: dict[str, tuple[float, str]] = {}
logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    doc_id: int
    chunk_idx: int
    page: int
    source: str
    text: str
    score: float


async def rewrite_query(question: str, history: list[dict]) -> str:
    if not history:
        return question
    key = hashlib.sha256(
        (question + "|" + history[-1]["content"][:200]).encode("utf-8")
    ).hexdigest()
    now = time.monotonic()
    cached = _rewrite_cache.get(key)
    if cached is not None and now - cached[0] < 3600:
        return cached[1]

    try:
        hist_text = "\n".join(
            f"{m['role']}: {m['content'][:200]}" for m in history[-6:]
        )
        chat = DashScopeChat(temperature=0.2, max_tokens=100)
        resp = await asyncio.to_thread(
            chat.invoke,
            [
                SystemMessage(content=REWRITE_SYSTEM),
                HumanMessage(content=f"【对话历史】\n{hist_text}\n\n【当前问题】{question}"),
            ],
        )
        text = str(resp.content).strip().strip("「」\"'").strip()
        if not text:
            return question
        if len(_rewrite_cache) > 512:
            _rewrite_cache.clear()
        _rewrite_cache[key] = (now, text)
        return text
    except Exception:  # noqa: BLE001 - 改写失败退回原文检索
        return question


async def retrieve(
    question: str, history: list[dict] | None = None
) -> list[RetrievedChunk]:
    """返回重排后的相关分块（可能为空）。"""
    history = history or []
    total = await asyncio.to_thread(get_count)
    if total == 0:
        return []

    query = await rewrite_query(question, history)

    vectorstore = get_vectorstore(DashScopeEmbeddings())
    k = min(settings.mmr_k, total)
    fetch_k = max(k, min(settings.fetch_k, total))
    docs = await asyncio.to_thread(
        vectorstore.max_marginal_relevance_search,
        query,
        k=k,
        fetch_k=fetch_k,
        lambda_mult=settings.mmr_lambda,
    )
    if not docs:
        return []

    ranked = None
    try:
        ranked = await asyncio.to_thread(
            rerank_documents, query, [d.page_content for d in docs], None
        )
    except Exception as exc:  # noqa: BLE001 - 重排服务不可用时降级，不阻断问答
        logger.warning("Rerank 不可用，降级为 MMR 顺序取前 N：%s", exc)

    chunks: list[RetrievedChunk] = []
    if ranked is not None:
        # 双阈值：绝对下限判定"有无相关内容"，相对截断保留同一相关簇
        max_score = max((s for _, s in ranked), default=0.0)
        if max_score >= settings.rerank_floor:
            cutoff = max_score * settings.rerank_relative_cutoff
            for idx, score in ranked:
                if score < cutoff:
                    continue
                d = docs[idx]
                m = d.metadata
                chunks.append(
                    RetrievedChunk(
                        doc_id=int(m.get("doc_id", 0)),
                        chunk_idx=int(m.get("chunk_idx", 0)),
                        page=int(m.get("page") or 0),
                        source=str(m.get("source", "")),
                        text=d.page_content,
                        score=score,
                    )
                )
    else:
        # 降级：无重排分数，按 MMR 顺序取前 rerank_top_n，不做阈值过滤
        for d in docs[: settings.rerank_top_n]:
            m = d.metadata
            chunks.append(
                RetrievedChunk(
                    doc_id=int(m.get("doc_id", 0)),
                    chunk_idx=int(m.get("chunk_idx", 0)),
                    page=int(m.get("page") or 0),
                    source=str(m.get("source", "")),
                    text=d.page_content,
                    score=0.0,
                )
            )
    return chunks
