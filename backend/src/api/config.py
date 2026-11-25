"""
ClimateGuard AI - FastAPI Configuration (Day 7)
Environment-driven configuration with restrictive production defaults.
Never stores or exposes secrets.
"""

from dataclasses import dataclass
from typing import List
import os


@dataclass(frozen=True)
class APISettings:
    """Application and CORS settings loaded from environment variables."""
    app_name: str
    app_version: str
    environment: str
    cors_allowed_origins: List[str]
    api_prefix: str = "/api/v1"


def load_api_settings() -> APISettings:
    """Load API settings from environment with restrictive production defaults."""
    env = os.getenv("CG_ENV", "development").strip().lower()
    raw_origins = os.getenv("CG_CORS_ORIGINS", "").strip()

    if raw_origins:
        origins = [o.strip() for o in raw_origins.split(",") if o.strip()]
    elif env == "production":
        origins = []  # Restrictive default in production unless explicitly set
    else:
        origins = ["http://localhost:3000", "http://127.0.0.1:3000"]

    return APISettings(
        app_name=os.getenv("CG_APP_NAME", "ClimateGuard AI Research API"),
        app_version="0.7.0-prototype",
        environment=env,
        cors_allowed_origins=origins,
    )
