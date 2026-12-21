"""Application configuration loaded exclusively from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Runtime settings for RPF Duty Manager backend."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "RPF Duty Manager"
    APP_ENV: str = "development"
    DEBUG: bool = False

    DATABASE_URL: str
    TEST_DATABASE_URL: str | None = None

    SECRET_KEY: str
    SESSION_COOKIE_NAME: str = "rpf_session"
    CSRF_COOKIE_NAME: str = "rpf_csrf"
    SESSION_TTL_MINUTES: int = 480
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    LOGIN_RATE_LIMIT_MAX_ATTEMPTS: int = 10
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 300
    UPLOAD_RATE_LIMIT_MAX_ATTEMPTS: int = 20
    UPLOAD_RATE_LIMIT_WINDOW_SECONDS: int = 300

    UPLOAD_STORAGE_DIR: str = "backend/storage/uploads"
    MAX_UPLOAD_SIZE_MB: int = 10
    OCR_RETENTION_DAYS: int = 30
    TESSERACT_CMD: str = ""
    TESSDATA_PREFIX: str = ""

    PDF_FONT_PRIMARY: str = ""
    PDF_FONT_BOLD: str = ""

    @field_validator("COOKIE_SAMESITE")
    @classmethod
    def validate_samesite(cls, v: str) -> str:
        lower = v.lower()
        if lower not in {"lax", "strict", "none"}:
            raise ValueError("COOKIE_SAMESITE must be lax, strict, or none")
        return lower

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def upload_dir_path(self) -> Path:
        p = Path(self.UPLOAD_STORAGE_DIR)
        if not p.is_absolute():
            p = ROOT_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()
