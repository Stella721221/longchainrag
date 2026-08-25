"""问答接口：SSE 流式问答 + 回答反馈 + 相似问题推荐。

SSE 事件序列：
  meta      → {conversation_id, user_message_id, assistant_message_id}
  delta     → {text}（100ms 批量 flush 的增量 token）
  citations → [{index, doc_id, filename, page, snippet}]
  done      → {message_id} / error → {detail}

客户端断开：已生成内容按 done 保留、未生成按 error 落库，不浪费 token。
"""
import asyncio
import json
import time

from fastapi import APIRouter, Depends, HTTPException, Request, status
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import StreamingResponse

from ..api.deps import get_current_user, get_db
from ..config import settings
from ..core.ratelimit import chat_limiter
from ..database import SessionLocal
from ..models import Conversation, Message, User, utcnow
from ..schemas import (
    ChatStreamRequest,
    FeedbackRequest,
    SuggestionRequest,
    SuggestionResponse,
)
from ..services.chat_service import load_history
from ..services.rag.citation import extract_citations
from ..services.rag.dashscope_wrappers import DashScopeChat
from ..services.rag.generation import (
    NO_CONTENT_REPLY,
    astream_llm,
    build_messages,
)
from ..services.rag.retrieval import retrieve

router = APIRouter(prefix="/api/chat", tags=["chat"])

DELTA_FLUSH_INTERVAL = 0.1  # 秒
DELTA_BATCH_CHARS = 20

SUGGEST_SYSTEM = (
    "你是电商问答助手。根据用户最近的问答，生成 3 个用户可能继续追问的问题。"
    "每行输出一个问题，不要编号，不要任何其他内容。"
)


def _sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _get_owned_conversation(
    db: AsyncSession, conversation_id: int, user_id: int
) -> Conversation:
    conversation = await db.get(Conversation, conversation_id)
    if conversation is None or conversation.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "会话不存在")
    return conversation


@router.post("/stream")
async def chat_stream(
    body: ChatStreamRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not chat_limiter.allow(f"user:{user.id}"):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "提问过于频繁，请稍后再试"
        )

    # ---- 落库：用户消息 + 占位助手消息（状态 streaming）----
    if body.conversation_id is not None:
        conversation = await _get_owned_conversation(db, body.conversation_id, user.id)
    else:
        conversation = Conversation(
            user_id=user.id, title=body.message.strip()[:20] or "新对话"
        )
        db.add(conversation)
        await db.flush()
    conversation.updated_at = utcnow()

    user_msg = Message(
        conversation_id=conversation.id, role="user", content=body.message, status="done"
    )
    assistant_msg = Message(
        conversation_id=conversation.id, role="assistant", content="", status="streaming"
    )
    db.add(user_msg)
    db.add(assistant_msg)
    await db.commit()
    await db.refresh(user_msg)
    await db.refresh(assistant_msg)
    conversation_id = conversation.id

    async def _finalize(
        content: str,
        citations: list[dict] | None,
        msg_status: str,
        error: str | None = None,
    ) -> None:
        """流结束后用独立会话落库，保证与请求会话解耦、可取消。"""
        try:
            async with SessionLocal() as sdb:
                msg = await sdb.get(Message, assistant_msg.id)
                if msg is not None:
                    if content:
                        msg.content = content
                    msg.citations = citations or None
                    msg.status = msg_status
                    if error:
                        msg.error = error
                    await sdb.commit()
        except Exception:  # noqa: BLE001 - 持久化失败不影响已发出的流
            pass

    async def event_generator():
        full_text = ""
        citations: list[dict] | None = None
        try:
            yield _sse(
                "meta",
                {
                    "conversation_id": conversation_id,
                    "user_message_id": user_msg.id,
                    "assistant_message_id": assistant_msg.id,
                },
            )
            async with SessionLocal() as sdb:
                history = await load_history(
                    sdb, conversation_id, before_message_id=user_msg.id
                )
            # 检索阶段总超时：防止网络抖动时首 token 前无限等待
            chunks = await asyncio.wait_for(
                retrieve(body.message, history), timeout=settings.retrieve_timeout
            )

            if not chunks:
                full_text = NO_CONTENT_REPLY
                yield _sse("delta", {"text": full_text})
            else:
                messages = build_messages(body.message, chunks)
                pending: list[str] = []
                last_flush = time.monotonic()
                async for delta in astream_llm(messages):
                    pending.append(delta)
                    full_text += delta
                    now = time.monotonic()
                    if (
                        now - last_flush >= DELTA_FLUSH_INTERVAL
                        or len(pending) >= DELTA_BATCH_CHARS
                    ):
                        yield _sse("delta", {"text": "".join(pending)})
                        pending.clear()
                        last_flush = now
                    if await request.is_disconnected():
                        break
                if pending:
                    yield _sse("delta", {"text": "".join(pending)})

            citations = extract_citations(full_text, chunks)
            yield _sse("citations", citations)
            await _finalize(full_text, citations, "done")
            yield _sse("done", {"message_id": assistant_msg.id})
        except asyncio.CancelledError:
            # 客户端断开：有内容按 done 保留，无内容标记中断
            await _finalize(
                full_text,
                citations,
                "done" if full_text else "error",
                None if full_text else "连接中断，回答未生成",
            )
            raise
        except Exception as exc:  # noqa: BLE001
            await _finalize(
                full_text,
                citations,
                "done" if full_text else "error",
                None if full_text else str(exc)[:500],
            )
            yield _sse("error", {"detail": str(exc)[:500]})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/messages/{message_id}/feedback")
async def message_feedback(
    message_id: int,
    body: FeedbackRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = (
        await db.execute(
            select(Message)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(Message.id == message_id, Conversation.user_id == user.id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "消息不存在")
    row.feedback = body.feedback
    await db.commit()
    return {"message": "反馈已记录"}


@router.post("/suggestions", response_model=SuggestionResponse)
async def suggestions(
    body: SuggestionRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_conversation(db, body.conversation_id, user.id)
    last = (
        (
            await db.execute(
                select(Message)
                .where(Message.conversation_id == body.conversation_id)
                .order_by(Message.id.desc())
                .limit(2)
            )
        )
        .scalars()
        .all()
    )
    if not last or last[0].role != "assistant" or not last[0].content:
        raise HTTPException(400, "暂无回答内容，无法生成相似问题")
    answer = last[0].content
    question = next(
        (m.content for m in last[1:] if m.role == "user"), ""
    )

    chat = DashScopeChat(temperature=0.8, max_tokens=100)
    try:
        resp = await asyncio.to_thread(
            chat.invoke,
            [
                SystemMessage(content=SUGGEST_SYSTEM),
                HumanMessage(
                    content=f"【最近问题】{question[:500]}\n【回答】{answer[:800]}"
                ),
            ],
        )
        lines = [
            line.strip().lstrip("0123456789.、-— ").strip()
            for line in str(resp.content).splitlines()
            if line.strip()
        ][:3]
    except Exception:  # noqa: BLE001 - 推荐失败不阻塞主流程
        lines = []
    return SuggestionResponse(suggestions=lines)
