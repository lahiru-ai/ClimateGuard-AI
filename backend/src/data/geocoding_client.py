"""
ClimateGuard AI - Sri Lanka Location Search (Open-Meteo Geocoding Client)
Searches Sri Lankan cities, towns, and localities restricted to countryCode=LK.
Never fabricates locations or coordinates. Uses bounded LRU+TTL caching.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
import httpx

from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.data.ttl_cache import BoundedTTLCache

OPEN_METEO_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"


class GeocodingUpstreamError(RuntimeError):
    """Raised when the Open-Meteo Geocoding API fails or returns invalid data."""


@dataclass(frozen=True)
class GeocodingLocation:
    """Single geocoded Sri Lankan locality returned by Open-Meteo Geocoding API."""
    id: Optional[int]
    name: str
    latitude: float
    longitude: float
    country_code: str
    country: Optional[str]
    admin1: Optional[str]
    admin2: Optional[str]
    admin3: Optional[str]
    elevation_m: Optional[float]
    population: Optional[int]
    feature_code: Optional[str]
    timezone: Optional[str]
    source: str = "Open-Meteo Geocoding API (GeoNames)"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class GeocodingSearchResult:
    """Structured geocoding search response including ambiguity and cache flags."""
    query: str
    country_code: str
    count: int
    is_ambiguous: bool
    results: List[GeocodingLocation]
    retrieval_timestamp: str
    is_cached: bool
    cache_age_seconds: Optional[float]


class OpenMeteoGeocodingClient:
    """Async client for Open-Meteo Geocoding API restricted to Sri Lanka (LK)."""

    ATTRIBUTION = "Geocoding data by Open-Meteo.com & GeoNames"

    def __init__(
        self,
        base_url: str = OPEN_METEO_GEOCODING_URL,
        timeout_seconds: float = 8.0,
        cache: Optional[BoundedTTLCache[Tuple[str, int], List[GeocodingLocation]]] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ):
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be > 0.")
        self.base_url = base_url
        self.timeout_seconds = timeout_seconds
        self.cache = cache or BoundedTTLCache(max_entries=500, ttl_seconds=86400.0)
        self._external_client = http_client
        self._shared_client: Optional[httpx.AsyncClient] = None

    def set_shared_http_client(self, client: Optional[httpx.AsyncClient]) -> None:
        """Attach or detach an app-managed shared httpx.AsyncClient for connection pooling."""
        self._shared_client = client

    async def search_locations(
        self,
        query: str,
        limit: int = 5,
    ) -> GeocodingSearchResult:
        """
        Search Sri Lankan cities, towns, and localities via Open-Meteo Geocoding API.
        Enforces countryCode=LK and bounded result count.
        """
        cleaned = query.strip()
        if not cleaned:
            raise ValueError("Search query 'q' must not be empty.")
        if len(cleaned) > 100:
            raise ValueError("Search query 'q' must be 100 characters or fewer.")
        if limit < 1 or limit > 20:
            raise ValueError("limit must be between 1 and 20.")

        cache_key = (cleaned.lower(), limit)
        cached = self.cache.get(cache_key)
        if cached.hit and cached.value is not None:
            locs = cached.value
            return GeocodingSearchResult(
                query=cleaned,
                country_code="LK",
                count=len(locs),
                is_ambiguous=len(locs) > 1,
                results=locs,
                retrieval_timestamp=cached.retrieved_at or datetime.now(COLOMBO_TZ).isoformat(),
                is_cached=True,
                cache_age_seconds=cached.age_seconds,
            )

        params = {
            "name": cleaned,
            "count": limit,
            "language": "en",
            "format": "json",
            "countryCode": "LK",
        }
        headers = {"User-Agent": "ClimateGuard-AI/1.0 (Location-Search-SriLanka)"}

        try:
            active_client = self._external_client or self._shared_client
            if active_client is not None:
                resp = await active_client.get(
                    self.base_url,
                    params=params,
                    headers=headers,
                    timeout=self.timeout_seconds,
                )
            else:
                async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                    resp = await client.get(self.base_url, params=params, headers=headers)

            if resp.status_code == 429:
                raise GeocodingUpstreamError("Open-Meteo Geocoding API rate limit exceeded (HTTP 429).")
            resp.raise_for_status()
            payload = resp.json()
        except GeocodingUpstreamError:
            raise
        except httpx.TimeoutException as exc:
            raise GeocodingUpstreamError(
                f"Open-Meteo Geocoding request timed out after {self.timeout_seconds}s."
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise GeocodingUpstreamError(
                f"Open-Meteo Geocoding returned HTTP {exc.response.status_code}."
            ) from exc
        except (httpx.RequestError, ValueError) as exc:
            raise GeocodingUpstreamError(f"Open-Meteo Geocoding request failed: {exc}") from exc

        if not isinstance(payload, dict):
            raise GeocodingUpstreamError("Invalid Open-Meteo Geocoding response format.")

        raw_results = payload.get("results") or []
        if not isinstance(raw_results, list):
            raise GeocodingUpstreamError("Invalid Open-Meteo Geocoding 'results' field.")

        locations: List[GeocodingLocation] = []
        for item in raw_results:
            if not isinstance(item, dict):
                continue
            cc = str(item.get("country_code") or "").upper()
            if cc and cc != "LK":
                continue
            lat = item.get("latitude")
            lon = item.get("longitude")
            name = item.get("name")
            if lat is None or lon is None or not name:
                continue
            locations.append(
                GeocodingLocation(
                    id=item.get("id"),
                    name=str(name),
                    latitude=round(float(lat), 5),
                    longitude=round(float(lon), 5),
                    country_code="LK",
                    country=item.get("country"),
                    admin1=item.get("admin1"),
                    admin2=item.get("admin2"),
                    admin3=item.get("admin3"),
                    elevation_m=float(item["elevation"]) if item.get("elevation") is not None else None,
                    population=int(item["population"]) if item.get("population") is not None else None,
                    feature_code=item.get("feature_code"),
                    timezone=item.get("timezone"),
                )
            )
            if len(locations) >= limit:
                break

        retrieval_ts = datetime.now(COLOMBO_TZ).isoformat()
        self.cache.set(cache_key, locations, retrieved_at=retrieval_ts)

        return GeocodingSearchResult(
            query=cleaned,
            country_code="LK",
            count=len(locations),
            is_ambiguous=len(locations) > 1,
            results=locations,
            retrieval_timestamp=retrieval_ts,
            is_cached=False,
            cache_age_seconds=0.0,
        )
