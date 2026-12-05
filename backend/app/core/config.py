"""应用配置：唯一配置入口，业务代码禁止散落读取环境变量。"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]  # backend/


class Settings(BaseSettings):
    """从 backend/.env 与环境变量加载配置，环境变量优先级更高。"""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = "dev"
    database_url: str = "mysql+aiomysql://root:root@127.0.0.1:3306/star_dream?charset=utf8mb4"
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    session_ttl_days: int = 7
    policy_version: str = "v1.0"
    bcrypt_rounds: int = 12

    cookie_name: str = "sid"
    log_level: str = "INFO"

    # ---- AI ----
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    ai_timeout_seconds: int = 60
    ai_max_tokens: int = 2000
    ai_temperature: float = 0.7

    # ---- 配额与生成状态 ----
    daily_limit: int = 50
    cooldown_seconds: int = 60
    generation_lock_seconds: int = 90
    sse_chunk_chars: int = 120

    # ---- 敏感字段加密 ----
    encryption_key: str = ""
    encryption_key_version: int = 1

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def is_prod(self) -> bool:
        return self.app_env.lower() == "prod"

    @property
    def cookie_secure(self) -> bool:
        # 本地开发是 HTTP，加 Secure 后浏览器不会回传 Cookie
        return self.is_prod


settings = Settings()
