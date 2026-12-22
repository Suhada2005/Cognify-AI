from pathlib import Path
from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    PROJECT_NAME: str = "Cognify AI Backend"
    VERSION: str = "0.3.0-phase3"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    HOST: str = "127.0.0.1"
    PORT: int = 8000

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001"

    MAX_UPLOAD_SIZE_MB: Optional[int] = None
    STORAGE_DIR: str = "storage/uploads"

    # LLM Settings
    LLM_PROVIDER: str = "gemini"  # gemini, openai
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_BASE_URL: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4o-mini"

    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    # Database & Authentication Settings (Phase 2)
    DATABASE_URL: Optional[str] = None
    DATABASE_URL_SYNC: Optional[str] = None

    JWT_SECRET_KEY: str = "cognify-ai-dev-insecure-jwt-secret-key-change-in-production-min64chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    GOOGLE_CLIENT_ID: Optional[str] = None
    GOOGLE_CLIENT_SECRET: Optional[str] = None

    @field_validator("DATABASE_URL", "DATABASE_URL_SYNC", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", mode="before")
    @classmethod
    def parse_optional_strings(cls, v):
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v.strip()

    @field_validator("MAX_UPLOAD_SIZE_MB", mode="before")
    @classmethod
    def parse_max_upload_size(cls, v):
        """Allow optional MAX_UPLOAD_SIZE_MB in .env; treats empty strings/None as no size limit."""
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        try:
            val = int(v)
            return val if val > 0 else None
        except (ValueError, TypeError):
            return None

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def max_upload_size_bytes(self) -> Optional[int]:
        """Returns maximum upload size in bytes if configured, or None for unlimited."""
        if self.MAX_UPLOAD_SIZE_MB is not None and self.MAX_UPLOAD_SIZE_MB > 0:
            return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        return None

    @property
    def effective_database_url(self) -> str:
        """Returns configured DATABASE_URL or defaults to async SQLite in storage directory."""
        if self.DATABASE_URL and self.DATABASE_URL.strip():
            return self.DATABASE_URL.strip()
        db_path = self.storage_path.parent / "cognify.db"
        return f"sqlite+aiosqlite:///{db_path.as_posix()}"

    @property
    def effective_sync_database_url(self) -> str:
        """Returns synchronous database URL for Alembic migrations and synchronous tooling."""
        if self.DATABASE_URL_SYNC and self.DATABASE_URL_SYNC.strip():
            return self.DATABASE_URL_SYNC.strip()
        if self.DATABASE_URL and self.DATABASE_URL.strip():
            url = self.DATABASE_URL.strip()
            if url.startswith("postgresql+asyncpg://"):
                return url.replace("postgresql+asyncpg://", "postgresql://", 1)
            if url.startswith("sqlite+aiosqlite://"):
                return url.replace("sqlite+aiosqlite://", "sqlite://", 1)
            return url
        db_path = self.storage_path.parent / "cognify.db"
        return f"sqlite:///{db_path.as_posix()}"

    @property
    def storage_path(self) -> Path:
        base_dir = Path(__file__).resolve().parent.parent
        resolved = base_dir / self.STORAGE_DIR
        resolved.mkdir(parents=True, exist_ok=True)
        return resolved

    @property
    def is_llm_configured(self) -> bool:
        provider = self.LLM_PROVIDER.lower()
        if provider == "gemini":
            return bool(self.GEMINI_API_KEY and self.GEMINI_API_KEY.strip())
        # Default or openai / openrouter / groq
        return bool(self.OPENAI_API_KEY and self.OPENAI_API_KEY.strip())

    @property
    def active_model_name(self) -> str:
        provider = self.LLM_PROVIDER.lower()
        if provider == "gemini":
            return self.GEMINI_MODEL
        return self.OPENAI_MODEL


settings = Settings()
