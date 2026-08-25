"""会话接口：列表（分页+最后消息预览）/ 创建 / 详情 / 重命名 / 删除。

所有查询均按 user_id 隔离，跨用户访问一律 404（不泄露会话是否存在）。
"""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..api.deps import get_current_user, get_db
from ..models import Conversation, Message, User
from ..schemas import (
    ConversationCreate,
    ConversationDetail,
    ConversationOut,
    ConversationRename,
    MessageOut,
)

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


async def _get_owned_conversation(
    db: AsyncSession, conversation_id: int, user_id: int
) -> Conversation:
    conversation = await db.get(Conversation, conversation_id)
    if conversation is None or conversation.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "会话不存在")
    return conversation


@router.get("", response_model=list[ConversationOut])
async def list_conversations(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        (
            await db.execute(
                select(Conversation)
                .where(Conversation.user_id == user.id)
                .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    if not rows:
        return []

    # 每个会话的最后一条消息（两条查询批量取回，避免 N+1）
    last_ids = (
        await db.execute(
            select(Message.conversation_id, func.max(Message.id).label("mid"))
            .where(Message.conversation_id.in_([c.id for c in rows]))
            .group_by(Message.conversation_id)
        )
    ).all()
    mid_map = {cid: mid for cid, mid in last_ids}
    last_messages = (
        (await db.execute(select(Message).where(Message.id.in_(mid_map.values()))))
        .scalars()
        .all()
    )
    content_map = {m.id: m.content for m in last_messages}

    result = []
    for c in rows:
        mid = mid_map.get(c.id)
        preview = content_map.get(mid, "") if mid else ""
        result.append(
            ConversationOut(
                id=c.id,
                title=c.title,
                created_at=c.created_at,
                updated_at=c.updated_at,
                last_message=preview[:80] or None,
            )
        )
    return result


@router.post("", response_model=ConversationOut, status_code=201)
async def create_conversation(
    body: ConversationCreate | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conversation = Conversation(
        user_id=user.id, title=(body.title.strip() if body and body.title else "新对话")
    )
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)
    return ConversationOut(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
    )


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conversation = await _get_owned_conversation(db, conversation_id, user.id)
    messages = (
        (
            await db.execute(
                select(Message)
                .where(Message.conversation_id == conversation.id)
                .order_by(Message.id.asc())
            )
        )
        .scalars()
        .all()
    )
    return ConversationDetail(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        messages=[MessageOut.model_validate(m) for m in messages],
    )


@router.patch("/{conversation_id}", response_model=ConversationOut)
async def rename_conversation(
    conversation_id: int,
    body: ConversationRename,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conversation = await _get_owned_conversation(db, conversation_id, user.id)
    conversation.title = body.title.strip()
    await db.commit()
    return ConversationOut(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
    )


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conversation = await _get_owned_conversation(db, conversation_id, user.id)
    await db.delete(conversation)
    await db.commit()
