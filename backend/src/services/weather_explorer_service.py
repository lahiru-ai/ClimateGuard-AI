"""
ClimateGuard AI - Sri Lanka Weather Explorer Service (Stage 1)
Orchestrates Sri Lanka boundary validation, Open-Meteo geocoding, and
coordinate-based 24-hour NWP forecasts.

Logically separate from the 9-station Kalu Ganga monitoring and risk engines.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from backend.src.data.geocoding_client import OpenMeteoGeocodingClient
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.data.open_meteo_explorer_client import (
    EXPLORER_VARIABLE_UNITS,
    OpenMeteoExplorerClient,
)
from backend.src.gis.sri_lanka_boundary_validator import SriLankaBoundaryValidator


class LocationOutsideSriLankaError(ValueError):
    """Raised when requested coordinates lie outside Sri Lankan land territory."""


class WeatherExplorerService:
    """Service layer for Sri Lanka-wide location search and coordinate weather exploration."""

    def __init__(
        self,
        explorer_client: Optional[OpenMeteoExplorerClient] = None,
        geocoding_client: Optional[OpenMeteoGeocodingClient] = None,
        boundary_validator: Optional[SriLankaBoundaryValidator] = None,
    ):
        self.explorer_client = explorer_client or OpenMeteoExplorerClient()
        self.geocoding_client = geocoding_client or OpenMeteoGeocodingClient()
        self.boundary_validator = boundary_validator or SriLankaBoundaryValidator()

    async def search_locations(self, query: str, limit: int = 5) -> Dict[str, Any]:
        """Search Sri Lankan cities, towns, and localities via Open-Meteo Geocoding."""
        res = await self.geocoding_client.search_locations(query=query, limit=limit)
        return {
            "query": res.query,
            "country_code": res.country_code,
            "count": res.count,
            "is_ambiguous": res.is_ambiguous,
            "results": [loc.to_dict() for loc in res.results],
            "provider": "Open-Meteo Geocoding API",
            "attribution": self.geocoding_client.ATTRIBUTION,
            "retrieval_timestamp": res.retrieval_timestamp,
            "cache": {
                "is_cached": res.is_cached,
                "cache_age_seconds": res.cache_age_seconds,
            },
        }

    async def explore_weather(
        self,
        latitude: float,
        longitude: float,
        forecast_hours: int = 24,
        reference_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Validate that (latitude, longitude) is inside Sri Lanka and return
        current + hourly NWP forecast data with strict provenance and units.
        """
        self.explorer_client.validate_wgs84(latitude, longitude)
        validation = self.boundary_validator.validate(latitude, longitude)
        if not validation.is_valid:
            raise LocationOutsideSriLankaError(
                f"Coordinates ({latitude}, {longitude}) are outside Sri Lanka land territory: "
                f"{validation.reason}"
            )

        bundle = await self.explorer_client.fetch_point_forecast(
            latitude=latitude,
            longitude=longitude,
            forecast_hours=forecast_hours,
            reference_time=reference_time,
        )

        hourly_dicts = [pt.to_dict() for pt in bundle.hourly_forecast]
        current_weather = hourly_dicts[0] if hourly_dicts else None

        if bundle.is_stale:
            freshness = "stale_cached_fallback"
        elif bundle.is_cached:
            freshness = "fresh_cached"
        else:
            freshness = "fresh_live"

        return {
            "requested_coordinates": {
                "latitude": bundle.requested_latitude,
                "longitude": bundle.requested_longitude,
            },
            "resolved_location": {
                "grid_latitude": bundle.grid_latitude,
                "grid_longitude": bundle.grid_longitude,
                "model_latitude": bundle.resolved_latitude,
                "model_longitude": bundle.resolved_longitude,
                "elevation_m": bundle.elevation_m,
                "country_code": "LK",
                "boundary_validation": validation.to_dict(),
            },
            "timezone": bundle.timezone,
            "forecast_hours_requested": forecast_hours,
            "forecast_hours_returned": len(hourly_dicts),
            "current_weather": current_weather,
            "hourly_forecast": hourly_dicts,
            "units": EXPLORER_VARIABLE_UNITS,
            "provenance": {
                "provider": self.explorer_client.PROVIDER_NAME,
                "attribution": self.explorer_client.ATTRIBUTION,
                "data_tier": "remote_estimate",
                "data_label": "model_estimated_forecast",
                "is_physical_observation": False,
                "is_official_warning": False,
                "retrieval_timestamp": bundle.retrieval_timestamp,
                "forecast_generation_note": bundle.forecast_generation_note,
                "generation_time_ms": bundle.generation_time_ms,
                "disclaimer": (
                    "Model-estimated NWP forecast from Open-Meteo. NOT a physical weather station "
                    "observation and NOT an official Department of Meteorology warning or guaranteed condition."
                ),
            },
            "availability_and_freshness": {
                "data_available": len(hourly_dicts) > 0,
                "freshness_status": freshness,
                "is_cached": bundle.is_cached,
                "is_stale": bundle.is_stale,
                "cache_age_seconds": bundle.cache_age_seconds,
                "evaluated_at": (reference_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ).isoformat(),
            },
        }
