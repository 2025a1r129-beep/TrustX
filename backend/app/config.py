"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "TRUSTX AI"
    app_env: str = "development"
    debug: bool = False

    database_url: str = Field(
        default="postgresql+psycopg://trustx_user:trustx_dev_pass@127.0.0.1:5432/trustx_ai"
    )

    jwt_secret_key: str = Field(
        default="dev-only-change-in-production-trustx-ai-secret-key-9f4c2a"
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    allowed_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    rate_limit_default: str = "120/minute"
    max_upload_size_mb: int = 10

    llm_provider: str = "none"
    llm_api_key: str = ""
    llm_model: str = "gemini-2.0-flash"

    embedding_model: str = "all-MiniLM-L6-v2"
    enable_demo_mode: bool = True

    artifacts_dir: Path = BASE_DIR / "artifacts"
    uploads_dir: Path = BASE_DIR / "uploads"

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.artifacts_dir.mkdir(parents=True, exist_ok=True)
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    return settings
