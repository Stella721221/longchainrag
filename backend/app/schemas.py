"""Pydantic 请求/响应模型。"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# ---- Auth ----
class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=64)


class LoginRequest(BaseModel):
    username: str
    password: str


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(min_length=8, max_length=64)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    is_admin: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---- Conversations ----
class ConversationOut(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    last_message: str | None = None


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=100)


class ConversationRename(BaseModel):
    title: str = Field(min_length=1, max_length=100)


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    role: str
    content: str
    citations: list[dict] | None = None
    status: str
    feedback: int | None = None
    error: str | None = None
    created_at: datetime


class ConversationDetail(ConversationOut):
    messages: list[MessageOut] = []


# ---- Chat ----
class ChatStreamRequest(BaseModel):
    conversation_id: int | None = None
    message: str = Field(min_length=1, max_length=2000)


class FeedbackRequest(BaseModel):
    feedback: int = Field(ge=-1, le=1)


class SuggestionRequest(BaseModel):
    conversation_id: int


class SuggestionResponse(BaseModel):
    suggestions: list[str]


# ---- Admin / Documents ----
class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    original_name: str
    file_size: int
    status: str
    chunk_count: int
    total_pages: int
    progress: float
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class RebuildResponse(BaseModel):
    scheduled: int


class StatsOut(BaseModel):
    documents_total: int
    documents_indexed: int
    documents_processing: int
    documents_failed: int
    chunks_total: int
    vectors_total: int
    questions_7d: int
    feedback_like: int
    feedback_dislike: int
    embedding_cache_rows: int
    embedding_cache_hits: int
    embedding_cache_misses: int
