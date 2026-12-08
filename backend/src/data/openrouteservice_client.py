"""
ClimateGuard AI - OpenRouteService Directions V2 Client (Journey Weather Phase 1)
Implements RoutingProvider using POST /v2/directions/driving-car/geojson.

Safeguards:
- Reads OPENROUTESERVICE_API_KEY from environment (never hardcodes or logs secrets).
- Uses async httpx with explicit connect/read timeouts.
- Retries transient timeouts/network/5xx errors once; never retries 401/403/400/429.
- Caches successful routes for 6 hours in a bounded LRU+TTL cache; never caches errors.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
import math
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple
import httpx

from backend.src.api.config import load_local_env
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.data.routing_provider import (
    RouteNotFoundError,
    RouteResult,
    RouteSegment,
    RouteStep,
    RoutingAuthError,
    RoutingConfigError,
    RoutingProvider,
    RoutingRateLimitError,
    RoutingUpstreamError,
)
from backend.src.data.ttl_cache import BoundedTTLCache

ORS_DIRECTIONS_GEOJSON_URL = (
    "https://api.heigit.org/openrouteservice/v2/directions/driving-car/geojson"
)
ORS_ATTRIBUTION = "© openrouteservice.org by HeiGIT | Map data © OpenStreetMap contributors"


class OpenRouteServiceClient(RoutingProvider):
    """Async OpenRouteService Directions V2 client with 6-hour bounded route caching."""

    PROVIDER_NAME = "OpenRouteService Directions V2 (driving-car)"

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = ORS_DIRECTIONS_GEOJSON_URL,
        connect_timeout_seconds: float = 5.0,
        read_timeout_seconds: float = 10.0,
        cache: Optional[BoundedTTLCache[Tuple[Any, ...], RouteResult]] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ):
        load_local_env()
        self._explicit_api_key = api_key is not None
        self._api_key = (
            api_key if api_key is not None else os.getenv("OPENROUTESERVICE_API_KEY", "")
        ).strip()
        self.base_url = base_url
        self.timeout = httpx.Timeout(
            connect=connect_timeout_seconds,
            read=read_timeout_seconds,
            write=connect_timeout_seconds,
            pool=connect_timeout_seconds,
        )
        self.cache = cache or BoundedTTLCache(
            max_entries=200,
            ttl_seconds=21600.0,  # 6 hours
            stale_ttl_seconds=0.0,
        )
        self._external_client = http_client
        self._shared_client: Optional[httpx.AsyncClient] = None

    def set_shared_http_client(self, client: Optional[httpx.AsyncClient]) -> None:
        """Attach or detach an app-managed shared httpx.AsyncClient for connection pooling."""
        self._shared_client = client

    def _require_api_key(self) -> str:
        if not self._api_key and not self._explicit_api_key:
            load_local_env()
            self._api_key = os.getenv("OPENROUTESERVICE_API_KEY", "").strip()
        if not self._api_key:
            raise RoutingConfigError(
                "OPENROUTESERVICE_API_KEY is not configured on the backend."
            )
        return self._api_key

    @staticmethod
    def _validate_wgs84_pair(lat: float, lon: float) -> None:
        if (
            not isinstance(lat, (int, float))
            or not isinstance(lon, (int, float))
            or math.isnan(lat)
            or math.isinf(lat)
            or math.isnan(lon)
            or math.isinf(lon)
        ):
            raise ValueError("Route coordinates must be finite numeric values.")
        if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
            raise ValueError(f"Coordinates ({lat}, {lon}) out of WGS84 bounds.")

    @staticmethod
    def _build_cache_key(
        waypoints: Sequence[Tuple[float, float]],
        travel_mode: str,
    ) -> Tuple[Any, ...]:
        rounded = tuple((round(float(lat), 4), round(float(lon), 4)) for lat, lon in waypoints)
        return (rounded, travel_mode)

    def _parse_geojson_response(
        self,
        payload: Dict[str, Any],
        retrieval_ts: str,
    ) -> RouteResult:
        if not isinstance(payload, dict):
            raise RoutingUpstreamError("Invalid OpenRouteService response: expected JSON object.")

        features = payload.get("features")
        if not isinstance(features, list) or not features:
            raise RouteNotFoundError("OpenRouteService returned no route features for the requested waypoints.")

        feat = features[0]
        geom = feat.get("geometry") or {}
        if geom.get("type") != "LineString":
            raise RoutingUpstreamError(
                f"Unsupported OpenRouteService geometry type: {geom.get('type')!r}."
            )

        raw_coords = geom.get("coordinates")
        if not isinstance(raw_coords, list) or len(raw_coords) < 2:
            raise RoutingUpstreamError("OpenRouteService LineString geometry has fewer than 2 vertices.")

        coords: List[Tuple[float, float]] = []
        for pt in raw_coords:
            if not isinstance(pt, (list, tuple)) or len(pt) < 2:
                raise RoutingUpstreamError("Malformed coordinate vertex in OpenRouteService geometry.")
            lon = float(pt[0])
            lat = float(pt[1])
            self._validate_wgs84_pair(lat, lon)
            coords.append((lat, lon))

        props = feat.get("properties") or {}
        summary = props.get("summary") or {}
        total_dist_m = float(summary.get("distance") or 0.0)
        total_dur_s = float(summary.get("duration") or 0.0)

        raw_segments = props.get("segments") or []
        segments: List[RouteSegment] = []
        for seg in raw_segments:
            seg_dist = float(seg.get("distance") or 0.0)
            seg_dur = float(seg.get("duration") or 0.0)
            steps: List[RouteStep] = []
            for st in seg.get("steps") or []:
                wp = st.get("way_points") or [0, 0]
                if not isinstance(wp, (list, tuple)) or len(wp) < 2:
                    raise RoutingUpstreamError("Malformed step way_points in OpenRouteService response.")
                i_start, i_end = int(wp[0]), int(wp[1])
                if i_start < 0 or i_end >= len(coords) or i_start > i_end:
                    raise RoutingUpstreamError(
                        f"Out-of-bounds step way_points [{i_start}, {i_end}] for {len(coords)} vertices."
                    )
                steps.append(
                    RouteStep(
                        distance_m=float(st.get("distance") or 0.0),
                        duration_s=float(st.get("duration") or 0.0),
                        instruction=str(st.get("instruction") or ""),
                        way_points=(i_start, i_end),
                    )
                )
            segments.append(RouteSegment(distance_m=seg_dist, duration_s=seg_dur, steps=steps))

        if total_dist_m <= 0.0 and segments:
            total_dist_m = sum(s.distance_m for s in segments)
        if total_dur_s <= 0.0 and segments:
            total_dur_s = sum(s.duration_s for s in segments)

        warnings_raw = props.get("warnings") or []
        warnings = [str(w.get("message", w)) if isinstance(w, dict) else str(w) for w in warnings_raw]

        return RouteResult(
            coordinates=coords,
            total_distance_km=round(total_dist_m / 1000.0, 2),
            estimated_duration_minutes=round(total_dur_s / 60.0, 1),
            segments=segments,
            provider_name=self.PROVIDER_NAME,
            attribution=ORS_ATTRIBUTION,
            retrieval_timestamp=retrieval_ts,
            is_cached=False,
            cache_age_seconds=0.0,
            warnings=warnings,
        )

    async def _post_directions(self, body: Dict[str, Any]) -> Dict[str, Any]:
        api_key = self._require_api_key()
        headers = {
            "Authorization": api_key,
            "Content-Type": "application/json",
            "Accept": "application/json, application/geo+json",
            "User-Agent": "ClimateGuard-AI/1.0 (Journey-Routing-SriLanka)",
        }
        max_attempts = 2
        for attempt in range(max_attempts):
            try:
                active_client = self._external_client or self._shared_client
                if active_client is not None:
                    resp = await active_client.post(
                        self.base_url,
                        json=body,
                        headers=headers,
                        timeout=self.timeout,
                    )
                else:
                    async with httpx.AsyncClient(timeout=self.timeout) as client:
                        resp = await client.post(self.base_url, json=body, headers=headers)

                if resp.status_code in (401, 403):
                    raise RoutingAuthError(
                        f"OpenRouteService rejected API credentials (HTTP {resp.status_code})."
                    )
                if resp.status_code == 429:
                    raise RoutingRateLimitError("OpenRouteService rate limit exceeded (HTTP 429).")
                if resp.status_code in (400, 404, 422):
                    raise RouteNotFoundError(
                        f"OpenRouteService could not compute a route (HTTP {resp.status_code})."
                    )
                if resp.status_code >= 500:
                    if attempt + 1 < max_attempts:
                        await asyncio.sleep(0.3)
                        continue
                    raise RoutingUpstreamError(
                        f"OpenRouteService upstream error (HTTP {resp.status_code})."
                    )
                if not resp.is_success:
                    raise RoutingUpstreamError(
                        f"OpenRouteService unexpected HTTP {resp.status_code}."
                    )
                return resp.json()
            except (RoutingAuthError, RoutingRateLimitError, RouteNotFoundError, RoutingUpstreamError):
                raise
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                if attempt + 1 < max_attempts:
                    await asyncio.sleep(0.3)
                    continue
                raise RoutingUpstreamError(
                    f"OpenRouteService network/timeout error: {type(exc).__name__}."
                ) from exc
            except (httpx.RequestError, ValueError) as exc:
                raise RoutingUpstreamError(f"OpenRouteService request failed: {exc}") from exc

        raise RoutingUpstreamError("OpenRouteService request failed after retries.")

    async def calculate_route(
        self,
        waypoints: Sequence[Tuple[float, float]],
        travel_mode: str = "driving",
    ) -> RouteResult:
        if travel_mode != "driving":
            raise ValueError(f"Unsupported travel_mode '{travel_mode}'; only 'driving' is supported.")
        if len(waypoints) < 2:
            raise ValueError("At least 2 waypoints (origin and destination) are required.")
        if len(waypoints) > 22:
            raise ValueError("Maximum 22 waypoints (origin + 20 stops + destination) supported.")

        for lat, lon in waypoints:
            self._validate_wgs84_pair(lat, lon)

        cache_key = self._build_cache_key(waypoints, travel_mode)
        cached = self.cache.get(cache_key, allow_stale=False)
        if cached.hit and cached.value is not None:
            r = cached.value
            return RouteResult(
                coordinates=r.coordinates,
                total_distance_km=r.total_distance_km,
                estimated_duration_minutes=r.estimated_duration_minutes,
                segments=r.segments,
                provider_name=r.provider_name,
                attribution=r.attribution,
                retrieval_timestamp=r.retrieval_timestamp,
                is_cached=True,
                cache_age_seconds=cached.age_seconds,
                warnings=r.warnings,
            )

        # ORS expects [longitude, latitude] pairs
        ors_coords = [[round(float(lon), 6), round(float(lat), 6)] for lat, lon in waypoints]
        body = {
            "coordinates": ors_coords,
            "instructions": True,
            "geometry": True,
        }
        payload = await self._post_directions(body)
        retrieval_ts = datetime.now(COLOMBO_TZ).isoformat()
        result = self._parse_geojson_response(payload, retrieval_ts=retrieval_ts)
        self.cache.set(cache_key, result, retrieved_at=retrieval_ts)
        return result
