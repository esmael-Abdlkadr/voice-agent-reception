"""Process-wide configuration. Loads the repo-root .env on import."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEV_JWT_SECRET = "dev-jwt-secret-change-me"
DEV_SERVICE_KEY = "dev-service-key-change-me"
LLM_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b")


def _load_local_env() -> None:
    for parent in [Path.cwd(), *Path.cwd().parents]:
        env_path = parent / ".env"
        if env_path.exists():
            for line in env_path.read_text().splitlines():
                if not line or line.strip().startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
            return


_load_local_env()


def _normalize_db_url(url: str) -> str:
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


def _csv(name: str) -> tuple[str, ...]:
    return tuple(item.strip().rstrip("/") for item in os.getenv(name, "").split(",") if item.strip())


@dataclass(frozen=True)
class Settings:
    production: bool
    database_url: str
    web_origins: tuple[str, ...]
    api_public_url: str
    qdrant_url: str
    gemini_api_key: str
    embedding_model: str
    livekit_url: str
    livekit_api_key: str
    livekit_api_secret: str
    livekit_agent_name: str
    seed_admin_email: str
    seed_admin_password: str
    service_api_key: str
    jwt_secret: str
    jwt_expire_hours: int
    allow_private_webhooks: bool


def get_settings() -> Settings:
    settings = Settings(
        production=os.getenv("APP_ENV", "development") == "production",
        database_url=_normalize_db_url(
            os.getenv(
                "DATABASE_URL",
                "postgresql://voice_agent:voice_agent@localhost:5432/voice_agent_demo",
            )
        ),
        web_origins=_csv("WEB_ORIGINS"),
        api_public_url=os.getenv("API_PUBLIC_URL", "http://localhost:8000").rstrip("/"),
        qdrant_url=os.getenv("QDRANT_URL", ""),
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        embedding_model=os.getenv("EMBEDDING_MODEL", "gemini-embedding-001"),
        livekit_url=os.getenv("LIVEKIT_URL", ""),
        livekit_api_key=os.getenv("LIVEKIT_API_KEY", ""),
        livekit_api_secret=os.getenv("LIVEKIT_API_SECRET", ""),
        livekit_agent_name=os.getenv("LIVEKIT_AGENT_NAME", "voiceops-receptionist"),
        seed_admin_email=os.getenv("SEED_ADMIN_EMAIL", "admin@voiceops.dev"),
        seed_admin_password=os.getenv("SEED_ADMIN_PASSWORD", ""),
        service_api_key=os.getenv("SERVICE_API_KEY", DEV_SERVICE_KEY),
        jwt_secret=os.getenv("JWT_SECRET", DEV_JWT_SECRET),
        jwt_expire_hours=int(os.getenv("JWT_EXPIRE_HOURS", "168")),
        allow_private_webhooks=os.getenv("ALLOW_PRIVATE_WEBHOOKS", "false") == "true",
    )
    if settings.production and (
        settings.jwt_secret == DEV_JWT_SECRET or settings.service_api_key == DEV_SERVICE_KEY
    ):
        raise RuntimeError("Set JWT_SECRET and SERVICE_API_KEY before running in production")
    return settings


settings = get_settings()
