"""
ClimateGuard AI - Journey Weather Service (Journey Weather Phase 2)
Connects Phase 1 road routing & checkpoint generation with OpenMeteoExplorerClient
to produce a checkpoint-by-checkpoint journey weather report.

Safeguards:
- Nearest-hour forecast matching in Asia/Colombo with max 30-minute tolerance.
- Never interpolates rainfall or precipitation probability.
- Never uses current weather for future checkpoint arrival times.
- Preserves null values and marks unavailable horizons honestly.
- Handles partial weather failures without fabricating weather observations.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.data.open_meteo_explorer_client import (
    EXPLORER_VARIABLE_UNITS,
    ExplorerUpstreamError,
    HourlyWeatherPoint,
    OpenMeteoExplorerClient,
    PointForecastBundle,
)
from backend.src.services.journey_routing_service import (
    JourneyRoutingService,
    _parse_colombo_datetime,
)


def _match_hourly_forecast(
    hourly: Sequence[HourlyWeatherPoint],
    eta_dt: datetime,
    max_tolerance_minutes: float = 30.0,
) -> Tuple[Optional[HourlyWeatherPoint], Optional[float]]:
    """
    Find the nearest hourly forecast point to eta_dt within max_tolerance_minutes.
    Returns (matched_point, signed_offset_minutes) or (None, None).
    """
    best_pt: Optional[HourlyWeatherPoint] = None
    best_abs_min = float("inf")
    best_signed_min: Optional[float] = None

    for pt in hourly:
        pt_dt = datetime.fromisoformat(pt.timestamp).astimezone(COLOMBO_TZ)
        diff_min = (pt_dt - eta_dt).total_seconds() / 60.0
        abs_min = abs(diff_min)
        if abs_min < best_abs_min:
            best_abs_min = abs_min
            best_signed_min = round(diff_min, 1)
            best_pt = pt

    if best_pt is not None and best_abs_min <= max_tolerance_minutes:
        return best_pt, best_signed_min
    return None, None


class JourneyWeatherService:
    """Orchestrates road routing + batched Open-Meteo checkpoint forecast matching."""

    MAX_MATCH_TOLERANCE_MINUTES = 30.0
    MAX_FORECAST_HORIZON_HOURS = 168  # 7 days

    def __init__(
        self,
        routing_service: Optional[JourneyRoutingService] = None,
        explorer_client: Optional[OpenMeteoExplorerClient] = None,
    ):
        self.routing_service = routing_service or JourneyRoutingService()
        self.explorer_client = explorer_client or OpenMeteoExplorerClient()

    async def generate_journey_report(
        self,
        origin: Tuple[float, float, Optional[str]],
        destination: Tuple[float, float, Optional[str]],
        stops: Optional[Sequence[Tuple[float, float, Optional[str]]]] = None,
        departure_time: Optional[str] = None,
        travel_mode: str = "driving",
        reference_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Generate a complete route + checkpoint-matched weather report."""
        now_dt = (reference_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ)
        dep_dt = _parse_colombo_datetime(departure_time) if departure_time else now_dt

        if dep_dt < now_dt - timedelta(hours=1):
            raise ValueError("departure_time cannot be more than 1 hour in the past.")

        # 1. Compute road route & checkpoints (Phase 1, uses 6h route cache)
        route_data = await self.routing_service.calculate_journey_route(
            origin=origin,
            destination=destination,
            stops=stops,
            departure_time=dep_dt.isoformat(),
            travel_mode=travel_mode,
        )
        checkpoints = route_data["checkpoints"]

        # 2. Determine required Open-Meteo horizon from now_dt to final ETA
        last_eta_dt = datetime.fromisoformat(route_data["estimated_arrival_time"]).astimezone(COLOMBO_TZ)
        hours_ahead = math.ceil((last_eta_dt - now_dt).total_seconds() / 3600.0) + 2
        forecast_hours_needed = max(24, min(self.MAX_FORECAST_HORIZON_HOURS, hours_ahead))

        # 3. Fetch forecasts via OpenMeteoExplorerClient (grid-deduplicated & batched)
        coords = [(cp["latitude"], cp["longitude"]) for cp in checkpoints]
        bundles: List[Optional[PointForecastBundle]] = [None] * len(coords)
        weather_upstream_error: Optional[str] = None

        try:
            fetched = await self.explorer_client.fetch_multi_point_forecasts(
                coords,
                forecast_hours=forecast_hours_needed,
                reference_time=now_dt,
            )
            bundles = list(fetched)
        except ExplorerUpstreamError as exc:
            weather_upstream_error = str(exc)
            # Partial recovery: check individual cached/stale grid cells without fabricating
            for idx, (lat, lon) in enumerate(coords):
                bundles[idx] = self.explorer_client.get_stale_cached_forecast(
                    lat, lon, forecast_hours=forecast_hours_needed
                )

        # 4. Match each checkpoint ETA to its nearest hourly forecast slot (<= 30 min)
        checkpoint_reports: List[Dict[str, Any]] = []
        retrieval_timestamps: List[str] = []

        for cp, bundle in zip(checkpoints, bundles):
            eta_dt = datetime.fromisoformat(cp["estimated_arrival_timestamp"]).astimezone(COLOMBO_TZ)
            if bundle is None:
                checkpoint_reports.append(
                    {
                        **cp,
                        "forecast_timestamp_used": None,
                        "forecast_time_offset_minutes": None,
                        "forecast_availability_status": "unavailable",
                        "availability_reason": weather_upstream_error
                        or "Weather forecast unavailable for this checkpoint.",
                        "weather": None,
                        "provenance": {
                            "provider": self.explorer_client.PROVIDER_NAME,
                            "attribution": self.explorer_client.ATTRIBUTION,
                            "data_tier": "remote_estimate",
                            "data_label": "unavailable",
                            "is_physical_observation": False,
                            "is_official_warning": False,
                            "retrieval_timestamp": None,
                        },
                        "cache": None,
                    }
                )
                continue

            retrieval_timestamps.append(bundle.retrieval_timestamp)
            matched_pt, offset_min = _match_hourly_forecast(
                bundle.hourly_forecast,
                eta_dt=eta_dt,
                max_tolerance_minutes=self.MAX_MATCH_TOLERANCE_MINUTES,
            )

            if matched_pt is None:
                checkpoint_reports.append(
                    {
                        **cp,
                        "forecast_timestamp_used": None,
                        "forecast_time_offset_minutes": None,
                        "forecast_availability_status": "unavailable",
                        "availability_reason": (
                            "No Open-Meteo hourly forecast slot within 30 minutes of estimated arrival time "
                            "(likely outside available forecast horizon)."
                        ),
                        "weather": None,
                        "provenance": {
                            "provider": self.explorer_client.PROVIDER_NAME,
                            "attribution": self.explorer_client.ATTRIBUTION,
                            "data_tier": "remote_estimate",
                            "data_label": "unavailable",
                            "is_physical_observation": False,
                            "is_official_warning": False,
                            "retrieval_timestamp": bundle.retrieval_timestamp,
                        },
                        "cache": {
                            "is_cached": bundle.is_cached,
                            "is_stale": bundle.is_stale,
                            "cache_age_seconds": bundle.cache_age_seconds,
                            "grid_latitude": bundle.grid_latitude,
                            "grid_longitude": bundle.grid_longitude,
                        },
                    }
                )
            else:
                status = "stale" if bundle.is_stale else "available"
                checkpoint_reports.append(
                    {
                        **cp,
                        "forecast_timestamp_used": matched_pt.timestamp,
                        "forecast_time_offset_minutes": offset_min,
                        "forecast_availability_status": status,
                        "availability_reason": (
                            "Serving stale cached forecast due to upstream error."
                            if bundle.is_stale
                            else None
                        ),
                        "weather": matched_pt.to_dict(),
                        "provenance": {
                            "provider": self.explorer_client.PROVIDER_NAME,
                            "attribution": self.explorer_client.ATTRIBUTION,
                            "data_tier": "remote_estimate",
                            "data_label": "model_estimated_forecast",
                            "is_physical_observation": False,
                            "is_official_warning": False,
                            "retrieval_timestamp": bundle.retrieval_timestamp,
                        },
                        "cache": {
                            "is_cached": bundle.is_cached,
                            "is_stale": bundle.is_stale,
                            "cache_age_seconds": bundle.cache_age_seconds,
                            "grid_latitude": bundle.grid_latitude,
                            "grid_longitude": bundle.grid_longitude,
                        },
                    }
                )

        summary = self._build_summary(checkpoint_reports, weather_upstream_error)
        forecast_ret_ts = min(retrieval_timestamps) if retrieval_timestamps else None

        return {
            "journey_overview": {
                "origin": route_data["origin"],
                "destination": route_data["destination"],
                "stops": route_data["stops"],
                "travel_mode": route_data["travel_mode"],
                "timezone": "Asia/Colombo",
                "departure_timestamp": route_data["departure_time"],
                "estimated_arrival_timestamp": route_data["estimated_arrival_time"],
                "total_distance_km": route_data["total_distance_km"],
                "estimated_duration_minutes": route_data["estimated_duration_minutes"],
                "routing_provider": route_data["routing_provider"],
                "weather_provider": self.explorer_client.PROVIDER_NAME,
                "route_retrieval_timestamp": route_data["retrieval_timestamp"],
                "forecast_retrieval_timestamp": forecast_ret_ts,
            },
            "route_information": {
                "route_geometry": route_data["route_geometry"],
                "route_segments": route_data.get("route_segments", []),
                "total_distance_km": route_data["total_distance_km"],
                "estimated_duration_minutes": route_data["estimated_duration_minutes"],
                "checkpoint_count": route_data["checkpoint_count"],
                "routing_attribution": route_data["attribution"],
                "weather_attribution": self.explorer_client.ATTRIBUTION,
                "route_cache": route_data["cache"],
                "warnings": route_data["warnings"],
                "approximation_note": route_data["approximation_note"],
            },
            "checkpoints": checkpoint_reports,
            "journey_summary": summary,
            "units": EXPLORER_VARIABLE_UNITS,
            "official_advisories_separation_note": (
                "Official weather warnings and advisories from the Sri Lanka Department of Meteorology "
                "(was.meteo.gov.lk) are kept strictly separate from Open-Meteo model forecasts. "
                "Consult /api/v1/warnings/summary or official DMC/Meteo bulletins before travel."
            ),
        }

    @staticmethod
    def _build_summary(
        checkpoint_reports: List[Dict[str, Any]],
        weather_upstream_error: Optional[str],
    ) -> Dict[str, Any]:
        total = len(checkpoint_reports)
        with_fc = [c for c in checkpoint_reports if c["weather"] is not None]
        unavailable_cnt = sum(
            1 for c in checkpoint_reports if c["forecast_availability_status"] == "unavailable"
        )
        stale_cnt = sum(
            1 for c in checkpoint_reports if c["forecast_availability_status"] == "stale"
        )

        rains = [c["weather"]["rain_mm"] for c in with_fc if c["weather"]["rain_mm"] is not None]
        precips = [
            c["weather"]["precipitation_mm"]
            for c in with_fc
            if c["weather"]["precipitation_mm"] is not None
        ]
        temps = [
            c["weather"]["temperature_c"]
            for c in with_fc
            if c["weather"]["temperature_c"] is not None
        ]
        winds = [
            c["weather"]["wind_speed_kmh"]
            for c in with_fc
            if c["weather"]["wind_speed_kmh"] is not None
        ]
        gusts = [
            c["weather"]["wind_gusts_kmh"]
            for c in with_fc
            if c["weather"]["wind_gusts_kmh"] is not None
        ]
        vis = [
            c["weather"]["visibility_m"]
            for c in with_fc
            if c["weather"]["visibility_m"] is not None
        ]

        rain_cp_cnt = sum(1 for r in rains if r > 0.0)
        max_rain = round(max(rains), 2) if rains else None
        max_precip = round(max(precips), 2) if precips else None
        min_temp = round(min(temps), 1) if temps else None
        max_temp = round(max(temps), 1) if temps else None
        max_wind = round(max(winds), 1) if winds else None
        max_gust = round(max(gusts), 1) if gusts else None
        min_vis = round(min(vis), 0) if vis else None

        highlights: List[str] = []
        if rain_cp_cnt > 0 and max_rain is not None:
            highlights.append(
                f"Model forecasts indicate rainfall at {rain_cp_cnt} of {len(with_fc)} covered checkpoints "
                f"(up to {max_rain} mm/h)."
            )
        elif with_fc and rains:
            highlights.append("No rainfall is forecast at checkpoints with available model coverage.")

        if max_gust is not None and max_gust >= 35.0:
            highlights.append(
                f"Higher wind gusts (up to {max_gust} km/h) are forecast along part of the journey."
            )
        if min_vis is not None and min_vis < 5000.0:
            highlights.append(
                f"Reduced visibility (down to {int(min_vis)} m) is forecast at one or more checkpoints."
            )
        if unavailable_cnt > 0:
            highlights.append(
                f"Forecast coverage is unavailable for {unavailable_cnt} of {total} checkpoints"
                + (f" ({weather_upstream_error})." if weather_upstream_error else ".")
            )
        if stale_cnt > 0:
            highlights.append(
                f"{stale_cnt} checkpoint(s) are using stale cached forecasts due to an upstream error."
            )
        highlights.append(
            "All retrieved forecasts are Open-Meteo NWP model estimates (~9-11 km grid), "
            "not physical weather station observations, and do not guarantee road or travel safety."
        )

        return {
            "checkpoints_total": total,
            "checkpoints_with_forecast": len(with_fc),
            "checkpoints_unavailable": unavailable_cnt,
            "checkpoints_stale": stale_cnt,
            "rain_checkpoint_count": rain_cp_cnt,
            "max_rain_mm": max_rain,
            "max_precipitation_mm": max_precip,
            "min_temperature_c": min_temp,
            "max_temperature_c": max_temp,
            "max_wind_speed_kmh": max_wind,
            "max_wind_gusts_kmh": max_gust,
            "min_visibility_m": min_vis,
            "highlights": highlights,
            "disclaimer": (
                "Journey Weather Intelligence provides model-estimated forecasts matched to estimated "
                "arrival hours. It does not model live traffic, road closures, or travel safety."
            ),
        }
