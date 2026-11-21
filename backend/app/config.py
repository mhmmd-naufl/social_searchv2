"""Konfigurasi terpusat, type-safe, dan tervalidasi (pydantic-settings).

Semua nilai sensitif/bergantung lingkungan dibaca dari environment variable
atau ``backend/.env``. Variabel module-level tetap diekspor agar import lama
dan test monkeypatch tidak berubah.
"""

import os
from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Database
    MONGO_URI: str = "mongodb://localhost:27017"
    DB_NAME: str = "new_tiktok_db"
    COLLECTION_NAME: str = "videos"

    # API
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Scraper
    TIKTOK_COOKIES_JSON: str = ""
    TIKTOK_COOKIES_FILE: str = ""
    HEADLESS: bool = False
    CHROMEDRIVER_PATH: str = ""
    BROWSER_BINARY: str = ""

    # Analisis
    USE_KBBI_LEXICON: bool = False

    # LLM / Insight AI
    LLM_PROVIDER: Literal["groq", "openrouter"] = "groq"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = ""

    # Job queue (kosong = in-memory BackgroundTasks; isi = Celery + Redis)
    CELERY_BROKER_URL: str = ""
    CELERY_RESULT_BACKEND: str = ""

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _normalize_origins(cls, value):
        """Terima list/dict dari caller, simpan sebagai string koma."""
        if isinstance(value, (list, tuple, set)):
            return ",".join(str(item) for item in value)
        return value

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def cookies_file(self) -> str:
        if self.TIKTOK_COOKIES_FILE:
            return self.TIKTOK_COOKIES_FILE
        return os.path.join(os.path.dirname(__file__), "cookies.json")

    @property
    def celery_enabled(self) -> bool:
        return bool(self.CELERY_BROKER_URL.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

# Beberapa modul lama masih membaca os.getenv() langsung (misalnya
# analysis_comment.py). Ekspor nilai .env ke environ agar tetap konsisten
# tanpa mengubah perilaku. Nilai dari environment asli tetap menang.
for _key, _value in {
    "MONGO_URI": settings.MONGO_URI,
    "DB_NAME": settings.DB_NAME,
    "COLLECTION_NAME": settings.COLLECTION_NAME,
    "CORS_ORIGINS": settings.CORS_ORIGINS,
    "USE_KBBI_LEXICON": "1" if settings.USE_KBBI_LEXICON else "0",
    "HEADLESS": "1" if settings.HEADLESS else "0",
    "LLM_PROVIDER": settings.LLM_PROVIDER,
    "LLM_API_KEY": settings.LLM_API_KEY,
    "LLM_MODEL": settings.LLM_MODEL,
}.items():
    os.environ.setdefault(_key, _value)

# --- Backward-compatible exports ---
MONGO_URI = settings.MONGO_URI
DB_NAME = settings.DB_NAME
COLLECTION_NAME = settings.COLLECTION_NAME
CORS_ORIGINS = settings.cors_origins_list
TIKTOK_COOKIES_JSON = settings.TIKTOK_COOKIES_JSON
TIKTOK_COOKIES_FILE = settings.cookies_file
USE_KBBI_LEXICON = settings.USE_KBBI_LEXICON
LLM_PROVIDER = settings.LLM_PROVIDER
LLM_API_KEY = settings.LLM_API_KEY
LLM_MODEL = settings.LLM_MODEL
HEADLESS = settings.HEADLESS
CHROMEDRIVER_PATH = settings.CHROMEDRIVER_PATH
BROWSER_BINARY = settings.BROWSER_BINARY
CELERY_BROKER_URL = settings.CELERY_BROKER_URL
CELERY_RESULT_BACKEND = settings.CELERY_RESULT_BACKEND
