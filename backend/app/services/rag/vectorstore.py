"""ChromaDB 持久化向量库：单例客户端 + kb_chunks collection。

- 嵌入式 PersistentClient（零外部服务，符合"不用 Docker"约束）
- HNSW 索引参数在 collection 创建时锁定（cosine + M=16 + ef_construction=100）
- id 规则 f"{doc_id}:{chunk_idx}" → 幂等 upsert，重建索引可覆盖写入
"""
import logging

import chromadb
from chromadb.config import Settings as ChromaSettings
from langchain_chroma import Chroma

from ...config import settings

logger = logging.getLogger(__name__)

COLLECTION_NAME = "kb_chunks"
# 注意：chromadb 1.5.x 的键名为 hnsw:construction_ef（旧版 hnsw:ef_construction 已不识别）
COLLECTION_METADATA = {
    "hnsw:space": "cosine",
    "hnsw:M": 16,
    "hnsw:construction_ef": 100,
}

_client: chromadb.PersistentClient | None = None


def get_client() -> chromadb.PersistentClient:
    global _client
    if _client is None:
        settings.chroma_dir.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(
            path=str(settings.chroma_dir),
            settings=ChromaSettings(anonymized_telemetry=False, allow_reset=True),
        )
    return _client


def get_collection():
    return get_client().get_or_create_collection(
        name=COLLECTION_NAME, metadata=COLLECTION_METADATA
    )


def get_vectorstore(embeddings) -> Chroma:
    """LangChain Chroma 包装（检索侧使用，支持 MMR 等 LangChain 检索器）。"""
    return Chroma(
        client=get_client(),
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
    )


def get_count() -> int:
    try:
        return get_collection().count()
    except Exception:  # noqa: BLE001 - 未初始化时视为空库
        return 0


def delete_collection() -> None:
    """重建索引时删除整个 collection（随后 get_collection 会以原参数重建）。"""
    try:
        get_client().delete_collection(COLLECTION_NAME)
    except Exception as exc:  # noqa: BLE001
        logger.warning("删除 collection 失败（可能不存在）：%s", exc)
