"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "RPF Desk — Digital Duty Register"
    APP_ENV: str = "development"
    DEBUG: bool = False

    DATABASE_URL: str
    TEST_DATABASE_URL: str | None = None

    SECRET_KEY: str
    SESSION_COOKIE_NAME: str = "rpf_desk_session"
    CSRF_COOKIE_NAME: str = "rpf_desk_csrf"
    SESSION_TTL_MINUTES: int = 480
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    EXCEL_STORAGE_DIR: str = "backend/storage/excel"
    PDF_FONT_PRIMARY: str = ""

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
    def excel_dir_path(self) -> Path:
        p = Path(self.EXCEL_STORAGE_DIR)
        if not p.is_absolute():
            p = ROOT_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()
