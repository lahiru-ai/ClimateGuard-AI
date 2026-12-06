"""
ClimateGuard AI - Open-Meteo Coordinate-Based Weather Explorer Client
Retrieves hourly NWP forecasts for arbitrary WGS84 coordinates in Sri Lanka.

Key safeguards:
- Completely separate from the 9-station OpenMeteoCollector & SQLite repository.
- Requests all 13 hourly variables (keeping rain and total precipitation distinct).
- Preserves missing/unavailable values as None (never coerces null to 0.0).
- Supports single-point and multi-coordinate batch queries.
- Uses bounded TTL+LRU caching keyed on a snapped coordinate grid, preserving
  the original retrieval_timestamp and never caching upstream errors.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, asdict
from datetime import datetime
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple
import httpx

from backend.config import OPEN_METEO_BASE_URL
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.data.ttl_cache import BoundedTTLCache, snap_coordinates_to_grid

EXPLORER_HOURLY_VARIABLES: Tuple[str, ...] = (
    "temperature_2m",
    "apparent_temperature",
    "relative_humidity_2m",
    "precipitation",
    "rain",
    "precipitation_probability",
    "weather_code",
    "wind_speed_10m",
    "wind_direction_10m",
    "wind_gusts_10m",
    "cloud_cover",
    "visibility",
    "uv_index",
)

EXPLORER_VARIABLE_UNITS: Dict[str, str] = {
    "temperature_c": "°C",
    "apparent_temperature_c": "°C",
    "relative_humidity_pct": "%",
    "precipitation_mm": "mm (total liquid-equivalent precipitation: rain + showers)",
    "rain_mm": "mm (liquid rain only, excluding non-rain precipitation)",
    "precipitation_probability_pct": "%",
    "weather_code": "WMO 4677 code",
    "wind_speed_kmh": "km/h",
    "wind_direction_deg": "degrees (meteorological, 0-360)",
    "wind_gusts_kmh": "km/h",
    "cloud_cover_pct": "%",
    "visibility_m": "m",
    "uv_index": "index (dimensionless)",
}

WMO_WEATHER_CODE_LABELS: Dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow fall",
    73: "Moderate snow fall",
    75: "Heavy snow fall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


class ExplorerUpstreamError(RuntimeError):
    """Raised when Open-Meteo upstream API fails or returns an invalid payload."""


class ExplorerRateLimitError(ExplorerUpstreamError):
    """Raised when Open-Meteo returns HTTP 429 rate limit exceeded."""


@dataclass(frozen=True)
class HourlyWeatherPoint:
    """Single hourly NWP forecast record with explicit null preservation."""
    timestamp: str  # ISO-8601 +05:30 Asia/Colombo
    temperature_c: Optional[float]
    apparent_temperature_c: Optional[float]
    relative_humidity_pct: Optional[float]
    precipitation_mm: Optional[float]
    rain_mm: Optional[float]
    precipitation_probability_pct: Optional[float]
    weather_code: Optional[int]
    weather_condition: Optional[str]
    wind_speed_kmh: Optional[float]
    wind_direction_deg: Optional[float]
    wind_gusts_kmh: Optional[float]
    cloud_cover_pct: Optional[float]
    visibility_m: Optional[float]
    uv_index: Optional[float]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PointForecastBundle:
    """Forecast bundle for a single coordinate/grid cell."""
    requested_latitude: float
    requested_longitude: float
    grid_latitude: float
    grid_longitude: float
    resolved_latitude: Optional[float]
    resolved_longitude: Optional[float]
    elevation_m: Optional[float]
    timezone: str
    retrieval_timestamp: str
    forecast_generation_note: str
    generation_time_ms: Optional[float]
    hourly_forecast: List[HourlyWeatherPoint]
    is_cached: bool
    is_stale: bool
    cache_age_seconds: Optional[float]


@dataclass(frozen=True)
class PointWeatherWindowBundle:
    """Combined past/current and future forecast NWP window for a single coordinate."""
    requested_latitude: float
    requested_longitude: float
    grid_latitude: float
    grid_longitude: float
    resolved_latitude: Optional[float]
    resolved_longitude: Optional[float]
    elevation_m: Optional[float]
    timezone: str
    retrieval_timestamp: str
    reference_hour_iso: str
    forecast_generation_note: str
    generation_time_ms: Optional[float]
    past_current_hours: List[HourlyWeatherPoint]
    forecast_hours: List[HourlyWeatherPoint]
    soil_moisture_0_to_1cm: Optional[float]
    soil_moisture_1_to_3cm: Optional[float]
    is_cached: bool
    is_stale: bool
    cache_age_seconds: Optional[float]


def _safe_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        fval = float(val)
    except (TypeError, ValueError):
        return None
    if math.isnan(fval) or math.isinf(fval):
        return None
    return round(fval, 2)


def _safe_int(val: Any) -> Optional[int]:
    if val is None:
        return None
    try:
        fval = float(val)
    except (TypeError, ValueError):
        return None
    if math.isnan(fval) or math.isinf(fval):
        return None
    return int(round(fval))


def _normalize_colombo_iso(raw_ts: str) -> str:
    """Normalize Open-Meteo timestamp string into timezone-aware +05:30 ISO-8601."""
    if not isinstance(raw_ts, str) or not raw_ts.strip():
        raise ExplorerUpstreamError(f"Invalid timestamp in Open-Meteo payload: {raw_ts!r}")
    s = raw_ts.strip()
    if s.endswith("Z"):
        dt = datetime.fromisoformat(s[:-1] + "+00:00").astimezone(COLOMBO_TZ)
        return dt.isoformat()
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=COLOMBO_TZ)
    else:
        dt = dt.astimezone(COLOMBO_TZ)
    return dt.isoformat()


class OpenMeteoExplorerClient:
    """
    Async client for Open-Meteo coordinate-based hourly weather forecasts.
    Uses bounded TTL+LRU caching on a 0.05 deg grid (~5.5 km).
    """

    PROVIDER_NAME = "Open-Meteo NWP Forecast API"
    ATTRIBUTION = "Weather data by Open-Meteo.com (CC-BY 4.0)"

    def __init__(
        self,
        base_url: str = OPEN_METEO_BASE_URL,
        timeout_seconds: float = 8.0,
        grid_step_deg: float = 0.05,
        cache: Optional[BoundedTTLCache[Tuple[float, float, int], PointForecastBundle]] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ):
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be > 0.")
        self.base_url = base_url
        self.timeout_seconds = timeout_seconds
        self.grid_step_deg = grid_step_deg
        self.cache = cache or BoundedTTLCache(
            max_entries=500,
            ttl_seconds=2700.0,       # 45 minutes fresh
            stale_ttl_seconds=8100.0, # up to 3h total stale-while-error
        )
        self._external_client = http_client
        self._shared_client: Optional[httpx.AsyncClient] = None

    def set_shared_http_client(self, client: Optional[httpx.AsyncClient]) -> None:
        """Attach or detach an app-managed shared httpx.AsyncClient for connection pooling."""
        self._shared_client = client

    @staticmethod
    def validate_wgs84(latitude: float, longitude: float) -> None:
        if not isinstance(latitude, (int, float)) or not isinstance(longitude, (int, float)):
            raise ValueError("Latitude and longitude must be numeric.")
        if math.isnan(latitude) or math.isinf(latitude) or math.isnan(longitude) or math.isinf(longitude):
            raise ValueError("Latitude and longitude must be finite numbers.")
        if not (-90.0 <= latitude <= 90.0):
            raise ValueError(f"Latitude {latitude} out of range [-90, 90].")
        if not (-180.0 <= longitude <= 180.0):
            raise ValueError(f"Longitude {longitude} out of range [-180, 180].")

    def _build_params(
        self,
        latitudes: Sequence[float],
        longitudes: Sequence[float],
        forecast_hours: int,
    ) -> Dict[str, Any]:
        # Request enough forecast_days so slicing from current Asia/Colombo hour always covers forecast_hours
        forecast_days = max(2, min(8, math.ceil((forecast_hours + 24) / 24)))
        return {
            "latitude": ",".join(f"{lat:.4f}" for lat in latitudes),
            "longitude": ",".join(f"{lon:.4f}" for lon in longitudes),
            "hourly": ",".join(EXPLORER_HOURLY_VARIABLES),
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "precipitation_unit": "mm",
            "timezone": "Asia/Colombo",
            "forecast_days": forecast_days,
        }

    def _parse_single_payload(
        self,
        payload: Dict[str, Any],
        req_lat: float,
        req_lon: float,
        grid_lat: float,
        grid_lon: float,
        retrieval_ts: str,
        forecast_hours: int,
        reference_time: Optional[datetime] = None,
    ) -> PointForecastBundle:
        hourly = payload.get("hourly")
        if not isinstance(hourly, dict):
            raise ExplorerUpstreamError("Invalid Open-Meteo response: missing 'hourly' object.")

        times = hourly.get("time")
        if not isinstance(times, list) or not times:
            raise ExplorerUpstreamError("Invalid Open-Meteo response: missing or empty 'hourly.time'.")

        hourly_units = payload.get("hourly_units") or {}
        precip_unit = hourly_units.get("precipitation", "mm")
        if precip_unit != "mm":
            raise ExplorerUpstreamError(f"Unexpected precipitation unit '{precip_unit}'; expected 'mm'.")

        def col(name: str) -> List[Any]:
            arr = hourly.get(name)
            return arr if isinstance(arr, list) else []

        temps = col("temperature_2m")
        apparent_temps = col("apparent_temperature")
        humidities = col("relative_humidity_2m")
        precips = col("precipitation")
        rains = col("rain")
        precip_probs = col("precipitation_probability")
        codes = col("weather_code")
        wind_speeds = col("wind_speed_10m")
        wind_dirs = col("wind_direction_10m")
        wind_gusts = col("wind_gusts_10m")
        clouds = col("cloud_cover")
        visibilities = col("visibility")
        uvs = col("uv_index")

        ref_dt = (reference_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ)
        current_hour_iso = ref_dt.replace(minute=0, second=0, microsecond=0).isoformat()

        all_points: List[HourlyWeatherPoint] = []
        for idx, raw_t in enumerate(times):
            iso_t = _normalize_colombo_iso(raw_t)
            wcode = _safe_int(codes[idx]) if idx < len(codes) else None
            wlabel = WMO_WEATHER_CODE_LABELS.get(wcode) if wcode is not None else None

            all_points.append(
                HourlyWeatherPoint(
                    timestamp=iso_t,
                    temperature_c=_safe_float(temps[idx]) if idx < len(temps) else None,
                    apparent_temperature_c=_safe_float(apparent_temps[idx]) if idx < len(apparent_temps) else None,
                    relative_humidity_pct=_safe_float(humidities[idx]) if idx < len(humidities) else None,
                    precipitation_mm=_safe_float(precips[idx]) if idx < len(precips) else None,
                    rain_mm=_safe_float(rains[idx]) if idx < len(rains) else None,
                    precipitation_probability_pct=_safe_float(precip_probs[idx]) if idx < len(precip_probs) else None,
                    weather_code=wcode,
                    weather_condition=wlabel,
                    wind_speed_kmh=_safe_float(wind_speeds[idx]) if idx < len(wind_speeds) else None,
                    wind_direction_deg=_safe_float(wind_dirs[idx]) if idx < len(wind_dirs) else None,
                    wind_gusts_kmh=_safe_float(wind_gusts[idx]) if idx < len(wind_gusts) else None,
                    cloud_cover_pct=_safe_float(clouds[idx]) if idx < len(clouds) else None,
                    visibility_m=_safe_float(visibilities[idx]) if idx < len(visibilities) else None,
                    uv_index=_safe_float(uvs[idx]) if idx < len(uvs) else None,
                )
            )

        # Slice starting from current Asia/Colombo hour (inclusive) for forecast_hours
        start_idx = 0
        for i, pt in enumerate(all_points):
            if pt.timestamp >= current_hour_iso:
                start_idx = i
                break
        sliced = all_points[start_idx : start_idx + forecast_hours]
        if not sliced:
            sliced = all_points[:forecast_hours]

        gen_ms = _safe_float(payload.get("generationtime_ms"))
        return PointForecastBundle(
            requested_latitude=req_lat,
            requested_longitude=req_lon,
            grid_latitude=grid_lat,
            grid_longitude=grid_lon,
            resolved_latitude=_safe_float(payload.get("latitude")),
            resolved_longitude=_safe_float(payload.get("longitude")),
            elevation_m=_safe_float(payload.get("elevation")),
            timezone="Asia/Colombo",
            retrieval_timestamp=retrieval_ts,
            forecast_generation_note=(
                "Open-Meteo Forecast API does not expose an explicit NWP model-run timestamp; "
                "retrieval_timestamp reflects when the forecast was fetched."
            ),
            generation_time_ms=gen_ms,
            hourly_forecast=sliced,
            is_cached=False,
            is_stale=False,
            cache_age_seconds=0.0,
        )

    async def _request_open_meteo(self, params: Dict[str, Any]) -> Any:
        headers = {"User-Agent": "ClimateGuard-AI/1.0 (Weather-Explorer-SriLanka)"}
        max_attempts = 2
        for attempt in range(max_attempts):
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
                    raise ExplorerRateLimitError("Open-Meteo API rate limit exceeded (HTTP 429).")
                resp.raise_for_status()
                return resp.json()
            except ExplorerRateLimitError:
                raise
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                if attempt + 1 < max_attempts:
                    await asyncio.sleep(0.3)
                    continue
                raise ExplorerUpstreamError(
                    f"Open-Meteo request failed ({type(exc).__name__}) after {self.timeout_seconds}s timeout."
                ) from exc
            except httpx.HTTPStatusError as exc:
                raise ExplorerUpstreamError(
                    f"Open-Meteo returned HTTP {exc.response.status_code}."
                ) from exc
            except (httpx.RequestError, ValueError) as exc:
                raise ExplorerUpstreamError(f"Open-Meteo request failed: {exc}") from exc

    async def fetch_point_forecast(
        self,
        latitude: float,
        longitude: float,
        forecast_hours: int = 24,
        reference_time: Optional[datetime] = None,
    ) -> PointForecastBundle:
        """Fetch hourly forecast for one coordinate pair, using grid-snapped TTL cache."""
        self.validate_wgs84(latitude, longitude)
        if forecast_hours < 1 or forecast_hours > 72:
            raise ValueError("forecast_hours must be between 1 and 72.")

        grid_lat, grid_lon = snap_coordinates_to_grid(latitude, longitude, self.grid_step_deg)
        cache_key = (grid_lat, grid_lon, forecast_hours)

        cached = self.cache.get(cache_key, allow_stale=False)
        if cached.hit and cached.value is not None:
            b = cached.value
            return PointForecastBundle(
                requested_latitude=latitude,
                requested_longitude=longitude,
                grid_latitude=b.grid_latitude,
                grid_longitude=b.grid_longitude,
                resolved_latitude=b.resolved_latitude,
                resolved_longitude=b.resolved_longitude,
                elevation_m=b.elevation_m,
                timezone=b.timezone,
                retrieval_timestamp=b.retrieval_timestamp,
                forecast_generation_note=b.forecast_generation_note,
                generation_time_ms=b.generation_time_ms,
                hourly_forecast=b.hourly_forecast,
                is_cached=True,
                is_stale=False,
                cache_age_seconds=cached.age_seconds,
            )

        params = self._build_params([grid_lat], [grid_lon], forecast_hours=forecast_hours)
        try:
            payload = await self._request_open_meteo(params)
            if isinstance(payload, list):
                if not payload:
                    raise ExplorerUpstreamError("Open-Meteo returned an empty list.")
                payload = payload[0]
            if not isinstance(payload, dict):
                raise ExplorerUpstreamError("Open-Meteo returned unexpected JSON structure.")

            retrieval_ts = (reference_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ).isoformat()
            bundle = self._parse_single_payload(
                payload=payload,
                req_lat=latitude,
                req_lon=longitude,
                grid_lat=grid_lat,
                grid_lon=grid_lon,
                retrieval_ts=retrieval_ts,
                forecast_hours=forecast_hours,
                reference_time=reference_time,
            )
            self.cache.set(cache_key, bundle, retrieved_at=retrieval_ts)
            return bundle
        except ExplorerUpstreamError:
            stale = self.cache.get(cache_key, allow_stale=True)
            if stale.hit and stale.value is not None:
                b = stale.value
                return PointForecastBundle(
                    requested_latitude=latitude,
                    requested_longitude=longitude,
                    grid_latitude=b.grid_latitude,
                    grid_longitude=b.grid_longitude,
                    resolved_latitude=b.resolved_latitude,
                    resolved_longitude=b.resolved_longitude,
                    elevation_m=b.elevation_m,
                    timezone=b.timezone,
                    retrieval_timestamp=b.retrieval_timestamp,
                    forecast_generation_note=b.forecast_generation_note,
                    generation_time_ms=b.generation_time_ms,
                    hourly_forecast=b.hourly_forecast,
                    is_cached=True,
                    is_stale=True,
                    cache_age_seconds=stale.age_seconds,
                )
            raise

    def get_stale_cached_forecast(
        self,
        latitude: float,
        longitude: float,
        forecast_hours: int,
    ) -> Optional[PointForecastBundle]:
        """Return a stale cached bundle if available within the stale window."""
        grid_lat, grid_lon = snap_coordinates_to_grid(latitude, longitude, self.grid_step_deg)
        cache_key = (grid_lat, grid_lon, forecast_hours)
        stale = self.cache.get(cache_key, allow_stale=True)
        if not stale.hit or stale.value is None:
            return None
        b = stale.value
        return PointForecastBundle(
            requested_latitude=latitude,
            requested_longitude=longitude,
            grid_latitude=b.grid_latitude,
            grid_longitude=b.grid_longitude,
            resolved_latitude=b.resolved_latitude,
            resolved_longitude=b.resolved_longitude,
            elevation_m=b.elevation_m,
            timezone=b.timezone,
            retrieval_timestamp=b.retrieval_timestamp,
            forecast_generation_note=b.forecast_generation_note,
            generation_time_ms=b.generation_time_ms,
            hourly_forecast=b.hourly_forecast,
            is_cached=True,
            is_stale=stale.is_stale,
            cache_age_seconds=stale.age_seconds,
        )

    async def fetch_multi_point_forecasts(
        self,
        coordinates: Sequence[Tuple[float, float]],
        forecast_hours: int = 24,
        reference_time: Optional[datetime] = None,
    ) -> List[PointForecastBundle]:
        """
        Efficiently fetch forecasts for multiple coordinates using grid deduplication
        and Open-Meteo's comma-separated multi-coordinate batch API.
        """
        if not coordinates:
            return []
        if forecast_hours < 1 or forecast_hours > 168:
            raise ValueError("forecast_hours must be between 1 and 168.")

        results: Dict[int, PointForecastBundle] = {}
        uncached_grids: Dict[Tuple[float, float], List[int]] = {}

        for idx, (lat, lon) in enumerate(coordinates):
            self.validate_wgs84(lat, lon)
            grid_lat, grid_lon = snap_coordinates_to_grid(lat, lon, self.grid_step_deg)
            cache_key = (grid_lat, grid_lon, forecast_hours)
            cached = self.cache.get(cache_key, allow_stale=False)
            if cached.hit and cached.value is not None:
                b = cached.value
                results[idx] = PointForecastBundle(
                    requested_latitude=lat,
                    requested_longitude=lon,
                    grid_latitude=b.grid_latitude,
                    grid_longitude=b.grid_longitude,
                    resolved_latitude=b.resolved_latitude,
                    resolved_longitude=b.resolved_longitude,
                    elevation_m=b.elevation_m,
                    timezone=b.timezone,
                    retrieval_timestamp=b.retrieval_timestamp,
                    forecast_generation_note=b.forecast_generation_note,
                    generation_time_ms=b.generation_time_ms,
                    hourly_forecast=b.hourly_forecast,
                    is_cached=True,
                    is_stale=False,
                    cache_age_seconds=cached.age_seconds,
                )
            else:
                uncached_grids.setdefault((grid_lat, grid_lon), []).append(idx)

        if uncached_grids:
            grid_list = list(uncached_grids.keys())
            lats = [g[0] for g in grid_list]
            lons = [g[1] for g in grid_list]
            params = self._build_params(lats, lons, forecast_hours=forecast_hours)
            try:
                raw_payload = await self._request_open_meteo(params)
                payload_list = raw_payload if isinstance(raw_payload, list) else [raw_payload]
                if len(payload_list) != len(grid_list):
                    raise ExplorerUpstreamError(
                        f"Open-Meteo batch response count mismatch: expected {len(grid_list)}, got {len(payload_list)}."
                    )

                retrieval_ts = (reference_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ).isoformat()
                for (grid_lat, grid_lon), item_payload in zip(grid_list, payload_list):
                    indices = uncached_grids[(grid_lat, grid_lon)]
                    for idx in indices:
                        req_lat, req_lon = coordinates[idx]
                        bundle = self._parse_single_payload(
                            payload=item_payload,
                            req_lat=req_lat,
                            req_lon=req_lon,
                            grid_lat=grid_lat,
                            grid_lon=grid_lon,
                            retrieval_ts=retrieval_ts,
                            forecast_hours=forecast_hours,
                            reference_time=reference_time,
                        )
                        self.cache.set((grid_lat, grid_lon, forecast_hours), bundle, retrieved_at=retrieval_ts)
                        results[idx] = bundle
            except ExplorerUpstreamError:
                # If every uncached grid has a usable stale entry, return all with is_stale=True
                all_stale_recovered = True
                for (grid_lat, grid_lon), indices in uncached_grids.items():
                    for idx in indices:
                        req_lat, req_lon = coordinates[idx]
                        stale_b = self.get_stale_cached_forecast(req_lat, req_lon, forecast_hours)
                        if stale_b is None:
                            all_stale_recovered = False
                            break
                        results[idx] = stale_b
                    if not all_stale_recovered:
                        break
                if not all_stale_recovered:
                    raise

        return [results[i] for i in range(len(coordinates))]

    async def fetch_point_weather_window(
        self,
        latitude: float,
        longitude: float,
        past_days: int = 3,
        forecast_hours: int = 24,
        reference_time: Optional[datetime] = None,
    ) -> PointWeatherWindowBundle:
        """
        Fetch both recent past/current NWP hours (past_days) and upcoming forecast hours
        for a coordinate, strictly separated at reference_hour_iso.
        Never substitutes 0.0 for missing values and never mixes forecast into past/current.
        """
        self.validate_wgs84(latitude, longitude)
        past_days = max(1, min(7, int(past_days)))
        forecast_hours = max(1, min(72, int(forecast_hours)))
        grid_lat, grid_lon = snap_coordinates_to_grid(latitude, longitude, self.grid_step_deg)
        cache_key = ("window", grid_lat, grid_lon, past_days, forecast_hours)

        cached = self.cache.get(cache_key, allow_stale=False)
        if cached.hit and cached.value is not None:
            b: PointWeatherWindowBundle = cached.value
            return PointWeatherWindowBundle(
                requested_latitude=latitude,
                requested_longitude=longitude,
                grid_latitude=b.grid_latitude,
                grid_longitude=b.grid_longitude,
                resolved_latitude=b.resolved_latitude,
                resolved_longitude=b.resolved_longitude,
                elevation_m=b.elevation_m,
                timezone=b.timezone,
                retrieval_timestamp=b.retrieval_timestamp,
                reference_hour_iso=b.reference_hour_iso,
                forecast_generation_note=b.forecast_generation_note,
                generation_time_ms=b.generation_time_ms,
                past_current_hours=b.past_current_hours,
                forecast_hours=b.forecast_hours,
                soil_moisture_0_to_1cm=b.soil_moisture_0_to_1cm,
                soil_moisture_1_to_3cm=b.soil_moisture_1_to_3cm,
                is_cached=True,
                is_stale=False,
                cache_age_seconds=cached.age_seconds,
            )

        forecast_days = max(2, math.ceil(forecast_hours / 24) + 1)
        params: Dict[str, Any] = {
            "latitude": f"{grid_lat:.4f}",
            "longitude": f"{grid_lon:.4f}",
            "hourly": ",".join(
                list(EXPLORER_HOURLY_VARIABLES)
                + ["soil_moisture_0_to_1cm", "soil_moisture_1_to_3cm"]
            ),
            "precipitation_unit": "mm",
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "past_days": past_days,
            "forecast_days": forecast_days,
            "timezone": "Asia/Colombo",
        }

        try:
            raw_payload = await self._request_open_meteo(params)
            payload = raw_payload[0] if isinstance(raw_payload, list) else raw_payload
            hourly = payload.get("hourly")
            if not isinstance(hourly, dict):
                raise ExplorerUpstreamError("Invalid Open-Meteo response: missing 'hourly' object.")
            times = hourly.get("time")
            if not isinstance(times, list) or not times:
                raise ExplorerUpstreamError("Invalid Open-Meteo response: missing or empty 'hourly.time'.")

            hourly_units = payload.get("hourly_units") or {}
            precip_unit = hourly_units.get("precipitation", "mm")
            if precip_unit != "mm":
                raise ExplorerUpstreamError(f"Unexpected precipitation unit '{precip_unit}'; expected 'mm'.")

            def col(name: str) -> List[Any]:
                arr = hourly.get(name)
                return arr if isinstance(arr, list) else []

            temps = col("temperature_2m")
            apparent_temps = col("apparent_temperature")
            humidities = col("relative_humidity_2m")
            precips = col("precipitation")
            rains = col("rain")
            precip_probs = col("precipitation_probability")
            codes = col("weather_code")
            wind_speeds = col("wind_speed_10m")
            wind_dirs = col("wind_direction_10m")
            wind_gusts = col("wind_gusts_10m")
            clouds = col("cloud_cover")
            visibilities = col("visibility")
            uvs = col("uv_index")
            sm_0_1 = col("soil_moisture_0_to_1cm")
            sm_1_3 = col("soil_moisture_1_to_3cm")

            ref_dt = (reference_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ)
            ref_hour_iso = ref_dt.replace(minute=0, second=0, microsecond=0).isoformat()
            retrieval_ts = ref_dt.isoformat()

            past_current: List[HourlyWeatherPoint] = []
            future_fc: List[HourlyWeatherPoint] = []
            latest_sm_0_1: Optional[float] = None
            latest_sm_1_3: Optional[float] = None

            for idx, raw_t in enumerate(times):
                iso_t = _normalize_colombo_iso(raw_t)
                wcode = _safe_int(codes[idx]) if idx < len(codes) else None
                wlabel = WMO_WEATHER_CODE_LABELS.get(wcode) if wcode is not None else None
                pt = HourlyWeatherPoint(
                    timestamp=iso_t,
                    temperature_c=_safe_float(temps[idx]) if idx < len(temps) else None,
                    apparent_temperature_c=_safe_float(apparent_temps[idx]) if idx < len(apparent_temps) else None,
                    relative_humidity_pct=_safe_float(humidities[idx]) if idx < len(humidities) else None,
                    precipitation_mm=_safe_float(precips[idx]) if idx < len(precips) else None,
                    rain_mm=_safe_float(rains[idx]) if idx < len(rains) else None,
                    precipitation_probability_pct=_safe_float(precip_probs[idx]) if idx < len(precip_probs) else None,
                    weather_code=wcode,
                    weather_condition=wlabel,
                    wind_speed_kmh=_safe_float(wind_speeds[idx]) if idx < len(wind_speeds) else None,
                    wind_direction_deg=_safe_float(wind_dirs[idx]) if idx < len(wind_dirs) else None,
                    wind_gusts_kmh=_safe_float(wind_gusts[idx]) if idx < len(wind_gusts) else None,
                    cloud_cover_pct=_safe_float(clouds[idx]) if idx < len(clouds) else None,
                    visibility_m=_safe_float(visibilities[idx]) if idx < len(visibilities) else None,
                    uv_index=_safe_float(uvs[idx]) if idx < len(uvs) else None,
                )
                if iso_t <= ref_hour_iso:
                    past_current.append(pt)
                    s1 = _safe_float(sm_0_1[idx]) if idx < len(sm_0_1) else None
                    s2 = _safe_float(sm_1_3[idx]) if idx < len(sm_1_3) else None
                    if s1 is not None:
                        latest_sm_0_1 = s1
                    if s2 is not None:
                        latest_sm_1_3 = s2
                else:
                    if len(future_fc) < forecast_hours:
                        future_fc.append(pt)

            bundle = PointWeatherWindowBundle(
                requested_latitude=latitude,
                requested_longitude=longitude,
                grid_latitude=grid_lat,
                grid_longitude=grid_lon,
                resolved_latitude=_safe_float(payload.get("latitude")),
                resolved_longitude=_safe_float(payload.get("longitude")),
                elevation_m=_safe_float(payload.get("elevation")),
                timezone="Asia/Colombo",
                retrieval_timestamp=retrieval_ts,
                reference_hour_iso=ref_hour_iso,
                forecast_generation_note=(
                    "Open-Meteo NWP Forecast/Analysis API (model estimate, NOT a physical gauge); "
                    "past/current hours (<= reference_hour) are strictly separated from future forecast hours."
                ),
                generation_time_ms=_safe_float(payload.get("generationtime_ms")),
                past_current_hours=past_current,
                forecast_hours=future_fc,
                soil_moisture_0_to_1cm=latest_sm_0_1,
                soil_moisture_1_to_3cm=latest_sm_1_3,
                is_cached=False,
                is_stale=False,
                cache_age_seconds=0.0,
            )
            self.cache.set(cache_key, bundle, retrieved_at=retrieval_ts)
            return bundle
        except ExplorerUpstreamError:
            stale = self.cache.get(cache_key, allow_stale=True)
            if stale.hit and stale.value is not None:
                b = stale.value
                return PointWeatherWindowBundle(
                    requested_latitude=latitude,
                    requested_longitude=longitude,
                    grid_latitude=b.grid_latitude,
                    grid_longitude=b.grid_longitude,
                    resolved_latitude=b.resolved_latitude,
                    resolved_longitude=b.resolved_longitude,
                    elevation_m=b.elevation_m,
                    timezone=b.timezone,
                    retrieval_timestamp=b.retrieval_timestamp,
                    reference_hour_iso=b.reference_hour_iso,
                    forecast_generation_note=b.forecast_generation_note,
                    generation_time_ms=b.generation_time_ms,
                    past_current_hours=b.past_current_hours,
                    forecast_hours=b.forecast_hours,
                    soil_moisture_0_to_1cm=b.soil_moisture_0_to_1cm,
                    soil_moisture_1_to_3cm=b.soil_moisture_1_to_3cm,
                    is_cached=True,
                    is_stale=stale.is_stale,
                    cache_age_seconds=stale.age_seconds,
                )
            raise
