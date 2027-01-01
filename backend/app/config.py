from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppConfig:
    gemini_api_key: str | None
    database_url: str
    cors_origins: tuple[str, ...]
    environment: str
    model_name: str = "gemini-4-live"

    @classmethod
    def load(cls) -> "AppConfig":
        raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
        origins = tuple(origin.strip() for origin in raw_origins.split(",") if origin.strip())
        database_url = os.getenv("DATABASE_URL", "sqlite:///./soft_skincare.db")
        if database_url.startswith("postgres://"):
            database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
        elif database_url.startswith("postgresql://"):
            database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)
        return cls(
            gemini_api_key=os.getenv("GEMINI_API_KEY"),
            database_url=database_url,
            cors_origins=origins,
            environment=os.getenv("APP_ENV", "development"),
        )


BASE_DIR = Path(__file__).resolve().parents[1]
CONFIG = AppConfig.load()
