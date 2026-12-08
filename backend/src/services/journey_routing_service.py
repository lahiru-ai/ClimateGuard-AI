"""
ClimateGuard AI - Journey Routing Service (Journey Weather Phase 1)
Orchestrates Sri Lanka boundary validation, road routing via RoutingProvider,
and adaptive step-duration checkpoint generation.

Independent of weather retrieval (Phase 2).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.data.openrouteservice_client import OpenRouteServiceClient
from backend.src.data.routing_provider import RoutingProvider
from backend.src.gis.sri_lanka_boundary_validator import SriLankaBoundaryValidator
from backend.src.services.checkpoint_generator import CheckpointGenerator
from backend.src.services.weather_explorer_service import LocationOutsideSriLankaError


def _parse_colombo_datetime(raw: Optional[str]) -> datetime:
    if not raw:
        return datetime.now(COLOMBO_TZ)
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO-8601 departure_time: {raw!r}") from exc
    if dt.tzinfo is None:
        return dt.replace(tzinfo=COLOMBO_TZ)
    return dt.astimezone(COLOMBO_TZ)


class JourneyRoutingService:
    """Service layer for Sri Lanka road-route calculation and checkpoint generation."""

    def __init__(
        self,
        routing_provider: Optional[RoutingProvider] = None,
        boundary_validator: Optional[SriLankaBoundaryValidator] = None,
        checkpoint_generator: Optional[CheckpointGenerator] = None,
    ):
        self.routing_provider = routing_provider or OpenRouteServiceClient()
        self.boundary_validator = boundary_validator or SriLankaBoundaryValidator()
        self.checkpoint_generator = checkpoint_generator or CheckpointGenerator()

    async def calculate_journey_route(
        self,
        origin: Tuple[float, float, Optional[str]],
        destination: Tuple[float, float, Optional[str]],
        stops: Optional[Sequence[Tuple[float, float, Optional[str]]]] = None,
        departure_time: Optional[str] = None,
        travel_mode: str = "driving",
    ) -> Dict[str, Any]:
        """Validate all waypoints in Sri Lanka, compute road route, and generate checkpoints."""
        dep_dt = _parse_colombo_datetime(departure_time)
        stop_list = list(stops or [])
        if len(stop_list) > 20:
            raise ValueError("A maximum of 20 intermediate stops is supported.")

        all_points: List[Tuple[str, float, float, Optional[str]]] = [
            ("origin", origin[0], origin[1], origin[2]),
            *[("stop", s[0], s[1], s[2]) for s in stop_list],
            ("destination", destination[0], destination[1], destination[2]),
        ]

        for role, lat, lon, _ in all_points:
            v = self.boundary_validator.validate(lat, lon)
            if not v.is_valid:
                raise LocationOutsideSriLankaError(
                    f"{role.capitalize()} coordinates ({lat}, {lon}) are outside Sri Lanka land territory: {v.reason}"
                )

        waypoints = [(lat, lon) for _, lat, lon, _ in all_points]
        route = await self.routing_provider.calculate_route(waypoints, travel_mode=travel_mode)

        max_cps = min(30, max(CheckpointGenerator.DEFAULT_MAX_CHECKPOINTS, len(stop_list) + 5))
        checkpoints = self.checkpoint_generator.generate(
            route=route,
            departure_time=dep_dt,
            origin_label=origin[2],
            destination_label=destination[2],
            stops=stop_list,
            max_checkpoints=max_cps,
        )

        point_labels: List[str] = [
            origin[2] or "Origin",
            *[s[2] or f"Stop {i + 1}" for i, s in enumerate(stop_list)],
            destination[2] or "Destination",
        ]
        route_segments: List[Dict[str, Any]] = []
        for idx, seg in enumerate(route.segments):
            from_lbl = point_labels[idx] if idx < len(point_labels) else f"Waypoint {idx + 1}"
            to_lbl = (
                point_labels[idx + 1]
                if idx + 1 < len(point_labels)
                else f"Waypoint {idx + 2}"
            )
            route_segments.append(
                {
                    "segment_index": idx,
                    "from_label": from_lbl,
                    "to_label": to_lbl,
                    "distance_km": round(seg.distance_m / 1000.0, 2),
                    "duration_minutes": round(seg.duration_s / 60.0, 1),
                }
            )

        eta_final = checkpoints[-1].estimated_arrival_timestamp if checkpoints else dep_dt.isoformat()

        return {
            "origin": {
                "latitude": origin[0],
                "longitude": origin[1],
                "name": origin[2] or "Origin",
            },
            "destination": {
                "latitude": destination[0],
                "longitude": destination[1],
                "name": destination[2] or "Destination",
            },
            "stops": [
                {"latitude": s[0], "longitude": s[1], "name": s[2] or f"Stop {i + 1}"}
                for i, s in enumerate(stop_list)
            ],
            "travel_mode": travel_mode,
            "timezone": "Asia/Colombo",
            "departure_time": dep_dt.isoformat(),
            "estimated_arrival_time": eta_final,
            "total_distance_km": route.total_distance_km,
            "estimated_duration_minutes": route.estimated_duration_minutes,
            "route_geometry": route.to_geojson_linestring(),
            "route_segments": route_segments,
            "checkpoint_count": len(checkpoints),
            "checkpoints": [cp.to_dict() for cp in checkpoints],
            "routing_provider": route.provider_name,
            "attribution": route.attribution,
            "retrieval_timestamp": route.retrieval_timestamp,
            "cache": {
                "is_cached": route.is_cached,
                "cache_age_seconds": route.cache_age_seconds,
            },
            "warnings": route.warnings,
            "approximation_note": (
                "Elapsed travel times use OpenRouteService step-level duration profiles "
                "(proportional haversine interpolation within individual steps). Live traffic, "
                "roadworks, and temporary closures are not modeled."
            ),
        }
