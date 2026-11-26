"""
ClimateGuard AI - FastAPI Application Entry Point (Day 7)
Configures OpenAPI documentation (/docs, /redoc), environment-driven CORS,
v1 routers, and safe global error handlers that never expose stack traces.
"""

from datetime import datetime
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.src.api.config import load_api_settings
from backend.src.api.v1.routes import router as v1_router
from backend.src.api.v1.notifications_routes import router as notifications_router
from backend.src.api.v1.assistant_routes import router as assistant_router
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.features.data_quality import DataQualityError


def create_app() -> FastAPI:
    """Create and configure the ClimateGuard AI FastAPI application."""
    settings = load_api_settings()

    is_prod = settings.environment == "production"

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
    )

    allow_headers = ["Content-Type", "Accept"] if is_prod else ["Content-Type", "Accept", "X-User-Id"]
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
        # Never expose internal stack traces or private paths to API clients
        return JSONResponse(
            status_code=500,
            content={
                "error": "InternalServerError",
                "detail": "An unexpected internal error occurred.",
                "timestamp": datetime.now(COLOMBO_TZ).isoformat(),
            },
        )

    app.include_router(v1_router)
    app.include_router(notifications_router)
    app.include_router(assistant_router)
    return app


app = create_app()
