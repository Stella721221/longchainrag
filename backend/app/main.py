"""FastAPI 应用入口：lifespan 初始化（建表/播种 admin/初始化 Chroma）、CORS、路由注册。"""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, update

from .api import admin_documents, auth, chat, conversations
from .config import settings
from .core.security import hash_password
from .database import SessionLocal, engine
from .models import Base, Document, User
from .services.rag.vectorstore import get_collection

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # 播种管理员账号 + 修复上次重启遗留的中间态文档
    async with SessionLocal() as db:
        admin = (
            await db.execute(select(User).where(User.username == "admin"))
        ).scalar_one_or_none()
        if admin is None:
            db.add(
                User(
                    username="admin",
                    password_hash=hash_password(settings.admin_initial_password),
                    is_admin=True,
                )
            )
            logger.info("已播种管理员账号 admin")
        stale = (
            await db.execute(
                update(Document)
                .where(Document.status.in_(["pending", "processing"]))
                .values(status="failed", error="服务重启导致处理中断，请点击重新索引")
            )
        ).rowcount
        if stale:
            logger.info("已标记 %d 个中断文档为 failed，请重新索引", stale)
        await db.commit()

    # 初始化 Chroma（失败不阻断认证等基础功能，仅告警）
    try:
        await asyncio.to_thread(get_collection)
        logger.info("Chroma 向量库已就绪")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Chroma 初始化失败（知识库功能不可用）：%s", exc)

    yield


app = FastAPI(
    title="电商商品知识库问答系统",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(conversations.router)
app.include_router(chat.router)
app.include_router(admin_documents.router)


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "api_key_configured": bool(settings.dashscope_api_key),
    }
