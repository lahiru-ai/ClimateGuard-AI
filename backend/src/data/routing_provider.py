"""
ClimateGuard AI - Road Routing Provider Abstraction (Journey Weather Phase 1)
Defines provider-agnostic route data structures, exception hierarchy, and
the RoutingProvider interface so routing backends can be swapped cleanly.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict, field
from typing import Any, Dict, List, Optional, Sequence, Tuple


class RoutingError(RuntimeError):
    """Base error for road routing failures."""


class RoutingConfigError(RoutingError):
    """Raised when routing provider credentials or configuration are missing."""


class RoutingAuthError(RoutingError):
    """Raised when the routing provider rejects credentials (HTTP 401/403)."""


class RoutingRateLimitError(RoutingError):
    """Raised when the routing provider rate limit is exceeded (HTTP 429)."""


class RouteNotFoundError(RoutingError):
    """Raised when no valid road route can be found between the supplied waypoints."""


class RoutingUpstreamError(RoutingError):
    """Raised on upstream 5xx, network timeout, or malformed routing payloads."""


@dataclass(frozen=True)
class RouteStep:
    """Single turn-by-turn step within a route segment."""
    distance_m: float
    duration_s: float
    instruction: str
    way_points: Tuple[int, int]  # (start_vertex_idx, end_vertex_idx)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RouteSegment:
    """Route segment between two consecutive waypoints (origin/stop/destination)."""
    distance_m: float
    duration_s: float
    steps: List[RouteStep] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "distance_m": self.distance_m,
            "duration_s": self.duration_s,
            "steps": [s.to_dict() for s in self.steps],
        }


@dataclass(frozen=True)
class RouteResult:
    """Validated road route returned by a RoutingProvider."""
    coordinates: List[Tuple[float, float]]  # Ordered WGS84 (latitude, longitude) vertices
    total_distance_km: float
    estimated_duration_minutes: float
    segments: List[RouteSegment]
    provider_name: str
    attribution: str
    retrieval_timestamp: str  # ISO-8601 +05:30 Asia/Colombo
    is_cached: bool = False
    cache_age_seconds: Optional[float] = 0.0
    warnings: List[str] = field(default_factory=list)

    def to_geojson_linestring(self) -> Dict[str, Any]:
        """Return standard RFC 7946 GeoJSON LineString ([lon, lat] order)."""
        return {
            "type": "LineString",
            "coordinates": [[round(lon, 6), round(lat, 6)] for lat, lon in self.coordinates],
        }


class RoutingProvider(ABC):
    """Abstract interface for road routing providers."""

    @abstractmethod
    async def calculate_route(
        self,
        waypoints: Sequence[Tuple[float, float]],
        travel_mode: str = "driving",
    ) -> RouteResult:
        """
        Calculate a road route passing through ordered (latitude, longitude) waypoints.
        Raises RoutingError subclasses on configuration, auth, rate-limit, or upstream errors.
        """
