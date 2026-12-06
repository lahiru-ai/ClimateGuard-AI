"""
ClimateGuard AI - FastAPI Configuration (Day 7)
Environment-driven configuration with restrictive production defaults.
Never stores or exposes secrets.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional
import os


def load_local_env(env_path: Optional[Path] = None) -> None:
    """Load key=value pairs from repo-root .env without overriding existing env vars."""
    target = env_path or (Path(__file__).resolve().parents[3] / ".env")
    if not target.is_file():
        return
    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


@dataclass(frozen=True)
class APISettings:
    """Application and CORS settings loaded from environment variables."""
    app_name: str
    app_version: str
    environment: str
    cors_allowed_origins: List[str]
    api_prefix: str = "/api/v1"
    weather_auto_collect_enabled: bool = False
    weather_collection_interval_minutes: int = 60
    admin_api_key_configured: bool = False


def load_api_settings() -> APISettings:
    """Load API settings from environment with restrictive production defaults."""
    load_local_env()
    env = os.getenv("CG_ENV", "development").strip().lower()
    raw_origins = os.getenv("CG_CORS_ORIGINS", "").strip()

    if raw_origins:
        origins = [o.strip() for o in raw_origins.split(",") if o.strip()]
    elif env == "production":
        origins = []  # Restrictive default in production unless explicitly set
    else:
        origins = ["http://localhost:3000", "http://127.0.0.1:3000"]

    auto_collect = os.getenv("CG_WEATHER_AUTO_COLLECT_ENABLED", "false").strip().lower() in (
        "1", "true", "yes"
    )
    try:
        interval_min = max(5, int(os.getenv("CG_WEATHER_COLLECTION_INTERVAL_MINUTES", "60").strip()))
    except ValueError:
        interval_min = 60

    return APISettings(
        app_name=os.getenv("CG_APP_NAME", "ClimateGuard AI Research API"),
        app_version="0.7.0-prototype",
        environment=env,
        cors_allowed_origins=origins,
        weather_auto_collect_enabled=auto_collect,
        weather_collection_interval_minutes=interval_min,
        admin_api_key_configured=bool(os.getenv("CG_ADMIN_API_KEY", "").strip()),
    )
