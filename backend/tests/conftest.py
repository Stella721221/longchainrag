"""测试夹具：隔离的临时 SQLite/Chroma/上传目录 + ASGI 客户端（含 lifespan）。

环境变量必须在导入 app 模块前设置（pydantic-settings 环境变量优先于 .env）。
"""
import os
import pathlib
import tempfile

import pytest
import pytest_asyncio

_tmp = pathlib.Path(tempfile.mkdtemp(prefix="longchainrag-test-"))
os.environ["DB_PATH"] = str(_tmp / "test.db")
os.environ["CHROMA_DIR"] = str(_tmp / "chroma")
os.environ["UPLOAD_DIR"] = str(_tmp / "uploads")
os.environ["JWT_SECRET"] = "test-secret"
os.environ["DASHSCOPE_API_KEY"] = ""
os.environ["ADMIN_INITIAL_PASSWORD"] = "123456"
# 测试间共享同一客户端 IP，调高限流阈值避免误伤
os.environ["RATE_LIMIT_AUTH"] = "1000"
os.environ["RATE_LIMIT_CHAT"] = "1000"
os.environ["RATE_LIMIT_UPLOAD"] = "1000"


@pytest_asyncio.fixture
async def client():
    import httpx

    from app.main import app

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as c:
            yield c


@pytest.fixture
def auth_headers():
    """返回可调用的 helper：用给定 token 构造请求头。"""

    def _make(token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    return _make
