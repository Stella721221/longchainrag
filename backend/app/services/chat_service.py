"""会话/消息持久化辅助：历史加载（供检索改写）、最终落库。"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..models import Message


async def load_history(
    db: AsyncSession,
    conversation_id: int,
    before_message_id: int | None = None,
    turns: int | None = None,
) -> list[dict]:
    """加载最近 N 轮已完成对话（供查询改写使用）。"""
    turns = turns or settings.max_history_turns
    query = select(Message).where(Message.conversation_id == conversation_id)
    if before_message_id is not None:
        query = query.where(Message.id < before_message_id)
    rows = (
        (await db.execute(query.order_by(Message.id.desc()).limit(turns * 2)))
        .scalars()
        .all()
    )
    return [
        {"role": m.role, "content": m.content}
        for m in reversed(rows)
        if m.status == "done"
    ]
