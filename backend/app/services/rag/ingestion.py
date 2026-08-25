"""文档入库流水线：PDF 解析 → 分块 → Embedding（带缓存）→ 写入 Chroma。

- asyncio 后台任务 + Semaphore(2) 限制并发，防打爆百炼 API 限流
- 状态机 pending → processing → indexed/failed，progress 驱动前端进度条
- 分块级 embedding 缓存：reindex/rebuild 只为新增分块调用 API
"""
import asyncio
import struct

from sqlalchemy.ext.asyncio import AsyncSession

from ...config import settings
from ...database import SessionLocal
from ...models import Document, EmbeddingCache
from . import stats
from .chunking import build_chunks, parse_pdf
from .dashscope_wrappers import DashScopeEmbeddings
from .vectorstore import get_collection

_ingest_semaphore = asyncio.Semaphore(2)
_tasks: set[asyncio.Task] = set()


def schedule_ingestion(doc_id: int) -> None:
    """上传后立即返回，处理在后台任务中进行。"""
    task = asyncio.create_task(process_document(doc_id))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


def _pack(vec: list[float]) -> bytes:
    return struct.pack(f"<{len(vec)}f", *vec)


def _unpack(data: bytes) -> list[float]:
    return list(struct.unpack(f"<{len(data) // 4}f", data))


async def _embed_with_cache(
    db: AsyncSession, chunks: list[dict]
) -> list[list[float]]:
    """优先命中 SQLite 分块级缓存，未命中批量调用 Embedding API 并写回。"""
    texts = [c["text"] for c in chunks]
    hashes = [c["chunk_hash"] for c in chunks]
    embeddings: list[list[float] | None] = [None] * len(chunks)
    missing_idx: list[int] = []

    for i, chunk_hash in enumerate(hashes):
        row = await db.get(EmbeddingCache, chunk_hash)
        if (
            row is not None
            and row.dim == settings.embedding_dim
            and row.model == settings.embedding_model
        ):
            embeddings[i] = _unpack(row.embedding)
            stats.record_cache_hit()
        else:
            missing_idx.append(i)
            stats.record_cache_miss()

    if missing_idx:
        embedder = DashScopeEmbeddings()
        vectors = await embedder.aembed_documents([texts[i] for i in missing_idx])
        for j, i in enumerate(missing_idx):
            embeddings[i] = vectors[j]
            db.add(
                EmbeddingCache(
                    chunk_hash=hashes[i],
                    embedding=_pack(vectors[j]),
                    model=settings.embedding_model,
                    dim=settings.embedding_dim,
                )
            )
        await db.commit()
    return [v for v in embeddings if v is not None]  # type: ignore[list-item]


async def process_document(doc_id: int) -> None:
    """单个文档的完整处理流程（独立会话，不占用请求会话）。"""
    async with _ingest_semaphore:
        async with SessionLocal() as db:
            doc = await db.get(Document, doc_id)
            if doc is None:
                return
            doc.status = "processing"
            doc.progress = 0.0
            doc.error = None
            await db.commit()
            original_name = doc.original_name

            try:
                path = settings.upload_dir / doc.uuid_name
                pages, err = await asyncio.to_thread(parse_pdf, path)
                if err:
                    raise ValueError(err)
                doc.total_pages = len(pages)
                doc.progress = 0.3
                await db.commit()

                chunks = await asyncio.to_thread(build_chunks, pages)
                if not chunks:
                    raise ValueError("文档未提取到有效分块")
                doc.progress = 0.5
                await db.commit()

                embeddings = await _embed_with_cache(db, chunks)
                doc.progress = 0.9
                await db.commit()

                await asyncio.to_thread(
                    _upsert_chunks, doc_id, original_name, chunks, embeddings
                )
                doc.status = "indexed"
                doc.chunk_count = len(chunks)
                doc.progress = 1.0
                await db.commit()
            except Exception as exc:  # noqa: BLE001 - 状态机统一落 failed
                doc.status = "failed"
                doc.error = str(exc)[:500]
                await db.commit()


def _upsert_chunks(
    doc_id: int,
    original_name: str,
    chunks: list[dict],
    embeddings: list[list[float]],
) -> None:
    """幂等 upsert：同 id 覆盖写入，支持 reindex/rebuild。"""
    collection = get_collection()
    collection.upsert(
        ids=[f"{doc_id}:{i}" for i in range(len(chunks))],
        embeddings=embeddings,
        documents=[c["text"] for c in chunks],
        metadatas=[
            {
                "doc_id": doc_id,
                "chunk_idx": i,
                "page": c["page"],
                "source": original_name,
                "chunk_hash": c["chunk_hash"],
            }
            for i, c in enumerate(chunks)
        ],
    )
