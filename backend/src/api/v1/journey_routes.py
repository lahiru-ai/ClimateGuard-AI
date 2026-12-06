"""
ClimateGuard AI - Journey Routing API v1 Routes (Phase 1)
Exposes POST /api/v1/journey/route for Sri Lanka road-route calculation
and adaptive checkpoint generation.
"""

from fastapi import APIRouter, HTTPException

from backend.src.api.schemas import (
    ErrorResponse,
    JourneyRouteRequest,
    JourneyRouteResponse,
    JourneyWeatherReportResponse,
)
from backend.src.data.routing_provider import (
    RouteNotFoundError,
    RoutingAuthError,
    RoutingConfigError,
    RoutingRateLimitError,
    RoutingUpstreamError,
)
from backend.src.services.journey_routing_service import JourneyRoutingService
from backend.src.services.journey_weather_service import JourneyWeatherService
from backend.src.services.weather_explorer_service import LocationOutsideSriLankaError

router = APIRouter(prefix="/api/v1/journey", tags=["Journey Weather v1"])
journey_routing_service = JourneyRoutingService()
journey_weather_service = JourneyWeatherService(routing_service=journey_routing_service)


@router.post(
    "/route",
    response_model=JourneyRouteResponse,
    responses={
        400: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    summary="Calculate Sri Lanka Road Route & Checkpoints",
    description=(
        "Validates origin, destination, and optional stops inside Sri Lanka, calculates a driving "
        "route via OpenRouteService Directions V2, and generates adaptive checkpoints with "
        "Asia/Colombo estimated arrival times. Independent of weather retrieval."
    ),
)
async def calculate_journey_route(payload: JourneyRouteRequest) -> JourneyRouteResponse:
    try:
        result = await journey_routing_service.calculate_journey_route(
            origin=(payload.origin.latitude, payload.origin.longitude, payload.origin.name),
            destination=(
                payload.destination.latitude,
                payload.destination.longitude,
                payload.destination.name,
            ),
            stops=[(s.latitude, s.longitude, s.name) for s in payload.stops],
            departure_time=payload.departure_time,
            travel_mode=payload.travel_mode,
        )
        return JourneyRouteResponse(**result)
    except LocationOutsideSriLankaError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RouteNotFoundError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RoutingRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except RoutingConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (RoutingAuthError, RoutingUpstreamError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post(
    "/report",
    response_model=JourneyWeatherReportResponse,
    responses={
        400: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    summary="Generate Journey Weather Intelligence Report",
    description=(
        "Calculates a Sri Lanka road route, generates adaptive checkpoints with Asia/Colombo "
        "arrival times, retrieves Open-Meteo forecasts for each checkpoint at its estimated "
        "arrival hour (<=30 min tolerance), and returns a complete journey weather report."
    ),
)
async def generate_journey_report(payload: JourneyRouteRequest) -> JourneyWeatherReportResponse:
    try:
        result = await journey_weather_service.generate_journey_report(
            origin=(payload.origin.latitude, payload.origin.longitude, payload.origin.name),
            destination=(
                payload.destination.latitude,
                payload.destination.longitude,
                payload.destination.name,
            ),
            stops=[(s.latitude, s.longitude, s.name) for s in payload.stops],
            departure_time=payload.departure_time,
            travel_mode=payload.travel_mode,
        )
        return JourneyWeatherReportResponse(**result)
    except LocationOutsideSriLankaError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RouteNotFoundError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RoutingRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except RoutingConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (RoutingAuthError, RoutingUpstreamError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
