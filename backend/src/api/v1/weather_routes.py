"""
ClimateGuard AI - Weather API v1 Routes (Day 15)
Exposes basin summaries, station details, separated history/forecast series,
collection status, and an admin-authenticated manual collection trigger.
"""

import hmac
import os
from typing import Optional
from fastapi import APIRouter, Header, HTTPException, Query

from backend.src.api.schemas import (
    ErrorResponse,
    WeatherBasinSummaryResponse,
    WeatherCollectResponse,
    WeatherSeriesResponse,
    WeatherStationDetailResponse,
    WeatherStationsOverviewResponse,
    WeatherStatusResponse,
)
from backend.src.services.weather_service import WeatherService

router = APIRouter(prefix="/api/v1/weather", tags=["Weather Integration v1"])
weather_service = WeatherService()


def _require_admin_key(x_admin_key: Optional[str]) -> None:
    expected = os.getenv("CG_ADMIN_API_KEY", "").strip()
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="Admin collection endpoint is disabled because CG_ADMIN_API_KEY is not configured.",
        )
    if not x_admin_key or not hmac.compare_digest(x_admin_key.strip(), expected):
        raise HTTPException(
            status_code=403,
            detail="Forbidden: valid X-Admin-Key header is required for manual weather collection.",
        )


@router.get(
    "/summary",
    response_model=WeatherBasinSummaryResponse,
    summary="Basin-Level Weather Summary",
    description="Returns aggregated Open-Meteo model-estimated weather summary across the 9 Kalu Ganga reference locations.",
)
def get_weather_summary() -> WeatherBasinSummaryResponse:
    return WeatherBasinSummaryResponse(**weather_service.get_basin_summary())


@router.get(
    "/stations",
    response_model=WeatherStationsOverviewResponse,
    summary="List Reference Weather Stations",
    description="Returns all 9 configured Kalu Ganga reference locations and their latest data availability.",
)
def list_weather_stations() -> WeatherStationsOverviewResponse:
    return WeatherStationsOverviewResponse(**weather_service.get_stations_overview())


@router.get(
    "/stations/{station_id}",
    response_model=WeatherStationDetailResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get Station Weather Detail",
    description="Returns latest validated weather estimates, engineered rainfall accumulations, and forecast preview for one station.",
)
def get_weather_station(station_id: str) -> WeatherStationDetailResponse:
    try:
        return WeatherStationDetailResponse(**weather_service.get_station_weather_detail(station_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get(
    "/history/{station_id}",
    response_model=WeatherSeriesResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get Stored Historical/Past Weather Series",
    description="Returns stored past/current Open-Meteo model-estimated observations (strictly excludes future forecasts).",
)
def get_weather_history(
    station_id: str,
    limit: int = Query(default=72, ge=1, le=240),
) -> WeatherSeriesResponse:
    try:
        records = weather_service.get_station_history(station_id, limit=limit)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return WeatherSeriesResponse(
        station_id=station_id,
        series_type="historical_past_current",
        count=len(records),
        records=records,
    )


@router.get(
    "/forecast/{station_id}",
    response_model=WeatherSeriesResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get Stored Weather Forecast Series",
    description="Returns stored future Open-Meteo forecast hours, clearly separated from past/current estimates.",
)
def get_weather_forecast(
    station_id: str,
    limit: int = Query(default=48, ge=1, le=96),
) -> WeatherSeriesResponse:
    try:
        records = weather_service.get_station_forecast(station_id, limit=limit)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return WeatherSeriesResponse(
        station_id=station_id,
        series_type="forecast",
        count=len(records),
        records=records,
    )


@router.get(
    "/status",
    response_model=WeatherStatusResponse,
    summary="Weather Collection Status & Freshness",
    description="Returns collection status, latest successful collection time, data freshness, source availability, and recent failures.",
)
def get_weather_status() -> WeatherStatusResponse:
    return WeatherStatusResponse(**weather_service.get_collection_status())


@router.post(
    "/collect",
    response_model=WeatherCollectResponse,
    responses={403: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
    summary="Admin-Only Manual Weather Collection Trigger",
    description="Triggers an immediate Open-Meteo collection across all 9 stations. Requires X-Admin-Key header.",
)
def trigger_weather_collection(
    x_admin_key: Optional[str] = Header(default=None, alias="X-Admin-Key"),
) -> WeatherCollectResponse:
    _require_admin_key(x_admin_key)
    run = weather_service.collect_all_stations(trigger_type="manual_admin")
    return WeatherCollectResponse(**run.to_dict())
