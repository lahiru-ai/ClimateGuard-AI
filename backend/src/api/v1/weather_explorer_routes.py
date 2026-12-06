"""
ClimateGuard AI - Sri Lanka Weather Explorer & Location Search API v1 Routes
Exposes GET /api/v1/locations/search and GET /api/v1/weather/explore.
"""

from fastapi import APIRouter, HTTPException, Query

from backend.src.api.schemas import (
    ErrorResponse,
    LocationSearchResponse,
    WeatherExploreResponse,
)
from backend.src.data.geocoding_client import GeocodingUpstreamError
from backend.src.data.open_meteo_explorer_client import (
    ExplorerRateLimitError,
    ExplorerUpstreamError,
)
from backend.src.services.weather_explorer_service import (
    LocationOutsideSriLankaError,
    WeatherExplorerService,
)

router = APIRouter(prefix="/api/v1", tags=["Weather Explorer v1"])
explorer_service = WeatherExplorerService()


@router.get(
    "/locations/search",
    response_model=LocationSearchResponse,
    responses={
        400: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    summary="Search Sri Lankan Locations",
    description=(
        "Searches Sri Lankan cities, towns, and localities using the Open-Meteo Geocoding API "
        "(restricted to countryCode=LK). Never invents locations or coordinates."
    ),
)
async def search_locations(
    q: str = Query(..., min_length=1, max_length=100, description="City, town, or locality name in Sri Lanka."),
    limit: int = Query(default=5, ge=1, le=20, description="Maximum number of results to return (1-20)."),
) -> LocationSearchResponse:
    try:
        result = await explorer_service.search_locations(query=q, limit=limit)
        return LocationSearchResponse(**result)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GeocodingUpstreamError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get(
    "/weather/explore",
    response_model=WeatherExploreResponse,
    responses={
        400: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    summary="Explore Coordinate-Based Weather Forecast in Sri Lanka",
    description=(
        "Retrieves current-hour and hourly NWP weather forecasts for any validated land coordinate "
        "in Sri Lanka using Open-Meteo, with Asia/Colombo timestamps and strict null preservation."
    ),
)
async def explore_weather(
    latitude: float = Query(..., ge=-90.0, le=90.0, description="WGS84 latitude in degrees."),
    longitude: float = Query(..., ge=-180.0, le=180.0, description="WGS84 longitude in degrees."),
    forecast_hours: int = Query(
        default=24,
        ge=1,
        le=72,
        description="Number of hourly forecast intervals to return (default 24, max 72).",
    ),
) -> WeatherExploreResponse:
    try:
        result = await explorer_service.explore_weather(
            latitude=latitude,
            longitude=longitude,
            forecast_hours=forecast_hours,
        )
        return WeatherExploreResponse(**result)
    except LocationOutsideSriLankaError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ExplorerRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except ExplorerUpstreamError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
