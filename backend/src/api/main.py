"""
ClimateGuard AI - FastAPI Application Entry Point (Day 7)
Configures OpenAPI documentation (/docs, /redoc), environment-driven CORS,
v1 routers, and safe global error handlers that never expose stack traces.
"""

from contextlib import asynccontextmanager
from datetime import datetime
import logging
import os
import time
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import httpx

from backend.src.api.config import load_api_settings
from backend.src.api.v1.routes import _risk_map_service, router as v1_router
from backend.src.api.v1.weather_routes import router as weather_router, weather_service
from backend.src.api.v1.weather_explorer_routes import (
    explorer_service,
    router as weather_explorer_router,
)
from backend.src.api.v1.journey_routes import (
    journey_routing_service,
    journey_weather_service,
    router as journey_router,
)
from backend.src.api.v1.notifications_routes import router as notifications_router
from backend.src.api.v1.assistant_routes import router as assistant_router
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.features.data_quality import DataQualityError
from backend.src.services.weather_service import WeatherBackgroundScheduler

logger = logging.getLogger("climateguard.api")


def _attach_shared_http_client(client: httpx.AsyncClient | None) -> None:
    """Attach or detach an app-scoped httpx.AsyncClient to external async API clients."""
    candidates = (
        getattr(explorer_service, "explorer_client", None),
        getattr(explorer_service, "geocoding_client", None),
        getattr(journey_routing_service, "routing_provider", None),
        getattr(journey_weather_service, "explorer_client", None),
        getattr(_risk_map_service, "explorer_client", None),
    )
    for target in candidates:
        setter = getattr(target, "set_shared_http_client", None)
        if callable(setter):
            setter(client)


def create_app() -> FastAPI:
    """Create and configure the ClimateGuard AI FastAPI application."""
    settings = load_api_settings()

    is_prod = settings.environment == "production"

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        app_instance.state.started_at_monotonic = time.monotonic()
        shared_http_client = httpx.AsyncClient(
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
            timeout=httpx.Timeout(connect=5.0, read=12.0, write=5.0, pool=5.0),
        )
        _attach_shared_http_client(shared_http_client)

        scheduler = WeatherBackgroundScheduler(
            weather_service=weather_service,
            interval_minutes=settings.weather_collection_interval_minutes,
        )
        app_instance.state.weather_scheduler = scheduler
        if settings.weather_auto_collect_enabled:
            scheduler.start()
            logger.info(
                "WeatherBackgroundScheduler started (interval=%dm)",
                settings.weather_collection_interval_minutes,
            )
        try:
            yield
        finally:
            try:
                await scheduler.stop()
            except Exception as exc:
                logger.warning("Error stopping WeatherBackgroundScheduler: %s", exc)
            _attach_shared_http_client(None)
            try:
                await shared_http_client.aclose()
            except Exception as exc:
                logger.warning("Error closing shared httpx.AsyncClient: %s", exc)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Research and demonstration API for flood and landslide risk assessment in "
            "selected areas of the Kalu Ganga basin, Sri Lanka. "
            "NOT an official public warning service."
        ),
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
        lifespan=lifespan,
    )

    allow_headers = (
        ["Authorization", "Content-Type", "Accept"]
        if is_prod
        else ["Authorization", "Content-Type", "Accept", "X-User-Id"]
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=allow_headers,
    )

    @app.exception_handler(DataQualityError)
    async def data_quality_exception_handler(request: Request, exc: DataQualityError) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content={
                "error": "DataQualityValidationError",
                "detail": str(exc),
                "timestamp": datetime.now(COLOMBO_TZ).isoformat(),
            },
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content={
                "error": "InvalidInputError",
                "detail": str(exc),
                "timestamp": datetime.now(COLOMBO_TZ).isoformat(),
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        safe_errors = [
            {"loc": list(err.get("loc", [])), "msg": err.get("msg", "Invalid value"), "type": err.get("type", "")}
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "error": "RequestValidationError",
                "detail": safe_errors,
                "timestamp": datetime.now(COLOMBO_TZ).isoformat(),
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        # Log server-side for diagnostics, but never expose internal stack traces or private paths to clients
        logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "error": "InternalServerError",
                "detail": "An unexpected internal error occurred.",
                "timestamp": datetime.now(COLOMBO_TZ).isoformat(),
            },
        )

    app.include_router(v1_router)
    app.include_router(weather_router)
    app.include_router(weather_explorer_router)
    app.include_router(journey_router)
    app.include_router(notifications_router)
    app.include_router(assistant_router)
    return app


app = create_app()
