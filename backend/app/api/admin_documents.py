"""知识库管理接口（仅管理员，require_admin 后端强制 403）。

上传校验三重防护：扩展名 .pdf + 文件头 %PDF- 魔数 + 20MB 大小限制；
存储名 uuid4.pdf 防路径穿越；整文件 sha256 去重（重复上传直接 409）。
"""
import asyncio
import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..api.deps import get_db, require_admin
from ..config import settings
from ..core.ratelimit import client_ip, upload_limiter
from ..models import Document, EmbeddingCache, Message, User
from ..schemas import DocumentOut, RebuildResponse, StatsOut
from ..services.rag import stats as cache_stats
from ..services.rag.ingestion import schedule_ingestion
from ..services.rag.vectorstore import get_count, get_collection, delete_collection

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])

MAX_UPLOAD_BYTES = settings.max_upload_mb * 1024 * 1024


async def _save_upload(file: UploadFile) -> tuple[str, str, str, int]:
    """保存上传文件并校验，返回 (uuid_name, original_name, sha256, size)。"""
    original_name = Path(file.filename or "unnamed").name
    if not original_name.lower().endswith(".pdf"):
        raise ValueError("仅支持 PDF 文件")
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError(f"文件超过 {settings.max_upload_mb}MB 限制")
    if not data.startswith(b"%PDF-"):
        raise ValueError("文件内容不是有效的 PDF")
    uuid_name = f"{uuid.uuid4().hex}.pdf"
    (settings.upload_dir / uuid_name).write_bytes(data)
    file_hash = hashlib.sha256(data).hexdigest()
    return uuid_name, original_name, file_hash, len(data)


@router.get("/documents", response_model=list[DocumentOut])
async def list_documents(db: AsyncSession = Depends(get_db)):
    rows = (
        (await db.execute(select(Document).order_by(Document.id.desc())))
        .scalars()
        .all()
    )
    return [DocumentOut.model_validate(d) for d in rows]


@router.post("/documents", response_model=DocumentOut, status_code=201)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    if not upload_limiter.allow(client_ip(request)):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "上传过于频繁，请稍后再试"
        )
    try:
        uuid_name, original_name, file_hash, size = await _save_upload(file)
    except ValueError as exc:
        raise HTTPException(400, str(exc))

    # 重复文档检测：命中则删除临时文件并返回已有记录信息
    existing = (
        await db.execute(select(Document).where(Document.file_hash == file_hash))
    ).scalar_one_or_none()
    if existing is not None:
        (settings.upload_dir / uuid_name).unlink(missing_ok=True)
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"文档已存在（同名内容）：{existing.original_name}",
        )

    doc = Document(
        uuid_name=uuid_name,
        original_name=original_name,
        file_hash=file_hash,
        file_size=size,
        status="pending",
        uploaded_by=user.id,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    schedule_ingestion(doc.id)
    return DocumentOut.model_validate(doc)


@router.get("/documents/{document_id}", response_model=DocumentOut)
async def get_document(
    document_id: int, db: AsyncSession = Depends(get_db)
):
    doc = await db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "文档不存在")
    return DocumentOut.model_validate(doc)


@router.post("/documents/{document_id}/reindex", response_model=DocumentOut)
async def reindex_document(
    document_id: int, db: AsyncSession = Depends(get_db)
):
    """失败重试 / 重新索引（命中 embedding 缓存，成本极低）。"""
    doc = await db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "文档不存在")
    doc.status = "pending"
    doc.progress = 0.0
    doc.error = None
    await db.commit()
    schedule_ingestion(doc.id)
    return DocumentOut.model_validate(doc)


@router.delete("/documents/{document_id}", status_code=204)
async def delete_document(
    document_id: int, db: AsyncSession = Depends(get_db)
):
    doc = await db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "文档不存在")
    # 删除向量（where 过滤 doc_id）+ 文件 + 数据库行
    await asyncio.to_thread(get_collection().delete, where={"doc_id": doc.id})
    (settings.upload_dir / doc.uuid_name).unlink(missing_ok=True)
    await db.delete(doc)
    await db.commit()


@router.post("/kb/rebuild", response_model=RebuildResponse)
async def rebuild_kb(db: AsyncSession = Depends(get_db)):
    """全库重建索引：删除 collection 重建，全部文档重新入灌（命中 embedding 缓存）。"""
    await asyncio.to_thread(delete_collection)
    await asyncio.to_thread(get_collection)  # 以原 HNSW 参数重建

    rows = (await db.execute(select(Document))).scalars().all()
    for doc in rows:
        doc.status = "pending"
        doc.progress = 0.0
        doc.error = None
    await db.commit()
    for doc in rows:
        schedule_ingestion(doc.id)
    return RebuildResponse(scheduled=len(rows))


@router.get("/stats", response_model=StatsOut)
async def kb_stats(db: AsyncSession = Depends(get_db)):
    doc_total = (
        await db.execute(select(func.count()).select_from(Document))
    ).scalar_one()
    status_counts = dict(
        (
            await db.execute(
                select(Document.status, func.count()).group_by(Document.status)
            )
        ).all()
    )
    chunks_total = (
        await db.execute(select(func.coalesce(func.sum(Document.chunk_count), 0)))
    ).scalar_one()
    vectors_total = await asyncio.to_thread(get_count)

    since = datetime.now(timezone.utc) - timedelta(days=7)
    questions_7d = (
        await db.execute(
            select(func.count())
            .select_from(Message)
            .where(Message.role == "user", Message.created_at >= since)
        )
    ).scalar_one()

    feedback_like = (
        await db.execute(
            select(func.count()).select_from(Message).where(Message.feedback == 1)
        )
    ).scalar_one()
    feedback_dislike = (
        await db.execute(
            select(func.count()).select_from(Message).where(Message.feedback == -1)
        )
    ).scalar_one()

    cache_rows = (
        await db.execute(select(func.count()).select_from(EmbeddingCache))
    ).scalar_one()
    snap = cache_stats.snapshot()

    return StatsOut(
        documents_total=doc_total,
        documents_indexed=status_counts.get("indexed", 0),
        documents_processing=status_counts.get("processing", 0)
        + status_counts.get("pending", 0),
        documents_failed=status_counts.get("failed", 0),
        chunks_total=chunks_total,
        vectors_total=vectors_total,
        questions_7d=questions_7d,
        feedback_like=feedback_like,
        feedback_dislike=feedback_dislike,
        embedding_cache_rows=cache_rows,
        embedding_cache_hits=snap["hits"],
        embedding_cache_misses=snap["misses"],
    )
