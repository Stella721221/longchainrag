"""应用配置：从 backend/.env 与环境变量加载（环境变量优先级更高）。"""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---- 密钥 ----
    dashscope_api_key: str = ""
    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_hours: int = 24

    # ---- 管理员 ----
    admin_initial_password: str = "123456"

    # ---- 存储路径 ----
    db_path: Path = DATA_DIR / "app.db"
    chroma_dir: Path = DATA_DIR / "chroma"
    upload_dir: Path = DATA_DIR / "uploads"

    # ---- CORS ----
    cors_origins: list[str] = ["http://localhost:5173"]

    # ---- 百炼模型配置 ----
    llm_model: str = "qwen-plus"
    embedding_model: str = "text-embedding-v3"
    embedding_dim: int = 1024
    embedding_batch_size: int = 10
    rerank_model: str = "gte-rerank-v2"

    # ---- RAG 参数 ----
    chunk_size: int = 800
    chunk_overlap: int = 120
    fetch_k: int = 20
    mmr_k: int = 8
    mmr_lambda: float = 0.7
    rerank_top_n: int = 4
    # gte-rerank-v2 分数校准（实测）：无匹配 ~0.006，弱相关 0.1~0.16，明确相关 0.25+
    rerank_floor: float = 0.1  # 最高分低于此值 → 判定知识库无相关内容
    rerank_relative_cutoff: float = 0.4  # 保留得分 >= 最高分*该比例的块
    max_history_turns: int = 3
    max_input_chars: int = 2000
    max_context_chars: int = 12000
    max_upload_mb: int = 20

    # ---- 限流（次/分钟）----
    rate_limit_auth: int = 10
    rate_limit_chat: int = 20
    rate_limit_upload: int = 30

    # ---- 网络超时防护（应对到百炼的网络不稳定）----
    dashscope_timeout: int = 60  # 单次请求超时秒数（SDK 默认 300 太长；流式请求为块间空闲超时）
    retrieve_timeout: float = 90.0  # 检索阶段总超时（含重试），防止首 token 前无限等待


settings = Settings()
