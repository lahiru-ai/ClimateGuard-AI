# ClimateGuard AI: Coordinate-Based Weather Explorer Backend (Stage 1) — Implementation Report

**Date:** 2026-12-05  
**Scope:** Sri Lanka-wide coordinate-based 24-hour weather forecast, location search, boundary validation, and bounded TTL caching.  

---

## 1. New Modules Created

| Module | Purpose |
| :--- | :--- |
| `backend/src/data/ttl_cache.py` | Thread-safe `BoundedTTLCache` (LRU + TTL + optional stale-while-error window) and `snap_coordinates_to_grid` (0.05° grid). |
| `backend/src/gis/sri_lanka_boundary_validator.py` | `SriLankaBoundaryValidator` using `lka_admin0.geojson` MultiPolygon ray-casting with a conservative non-rectangular coastal polygon fallback. |
| `backend/src/data/open_meteo_explorer_client.py` | Async `OpenMeteoExplorerClient` supporting single-point and multi-coordinate batching for all 13 hourly variables. |
| `backend/src/data/geocoding_client.py` | Async `OpenMeteoGeocodingClient` restricted to Sri Lanka (`countryCode=LK`) with ambiguity detection and 24-hour bounded cache. |
| `backend/src/services/weather_explorer_service.py` | `WeatherExplorerService` orchestrating boundary validation, geocoding, and Open-Meteo Explorer responses. |
| `backend/src/api/v1/weather_explorer_routes.py` | FastAPI v1 router exposing `GET /api/v1/locations/search` and `GET /api/v1/weather/explore`. |
| `backend/tests/test_weather_explorer.py` | Mocked unit and FastAPI integration test suite for Stage 1. |

Existing files updated minimally for schema/router wiring:
- `backend/src/api/schemas.py` (appended Stage 1 response schemas)
- `backend/src/api/main.py` (registered `weather_explorer_router`)

---

## 2. API Contracts

### 2.1 `GET /api/v1/locations/search`
- **Query Parameters:**
  - `q` (`str`, 1–100 chars, required): City, town, or locality name.
  - `limit` (`int`, 1–20, default `5`): Maximum results.
- **Response (`200 OK`, `LocationSearchResponse`):**
  - `query`, `country_code` (`"LK"`), `count`, `is_ambiguous` (`true` when `count > 1`), `results` (`id`, `name`, `latitude`, `longitude`, `country_code`, `country`, `admin1`, `admin2`, `admin3`, `elevation_m`, `population`, `feature_code`, `timezone`, `source`), `provider`, `attribution`, `retrieval_timestamp`, and `cache`.
- **Errors:** `400` (empty/invalid query), `422` (FastAPI query bounds), `502` (upstream Open-Meteo Geocoding failure).

### 2.2 `GET /api/v1/weather/explore`
- **Query Parameters:**
  - `latitude` (`float`, `-90..90`, required)
  - `longitude` (`float`, `-180..180`, required)
  - `forecast_hours` (`int`, `1..72`, default `24`)
- **Response (`200 OK`, `WeatherExploreResponse`):**
  - `requested_coordinates`, `resolved_location` (grid coords, Open-Meteo model coords, elevation, `boundary_validation`), `timezone` (`"Asia/Colombo"`), `forecast_hours_requested`, `forecast_hours_returned`, `current_weather`, `hourly_forecast`, `units`, `provenance`, and `availability_and_freshness`.
- **Errors:** `400` (outside Sri Lanka / ocean / non-finite), `422` (out-of-range query params), `429` (upstream rate limit), `502` (upstream timeout/HTTP/JSON failure).

---

## 3. Forecast Variables and Units

| Response Field | Open-Meteo Variable | Unit | Notes |
| :--- | :--- | :--- | :--- |
| `temperature_c` | `temperature_2m` | `°C` | 2m air temperature |
| `apparent_temperature_c` | `apparent_temperature` | `°C` | Feels-like temperature |
| `relative_humidity_pct` | `relative_humidity_2m` | `%` | 2m relative humidity |
| `precipitation_mm` | `precipitation` | `mm` | Total liquid-equivalent precipitation (rain + showers); kept distinct from `rain_mm` |
| `rain_mm` | `rain` | `mm` | Liquid rain only |
| `precipitation_probability_pct` | `precipitation_probability` | `%` | Preserved as `null` if unavailable |
| `weather_code` / `weather_condition` | `weather_code` | `WMO 4677` | Mapped to human-readable label; `null` if missing |
| `wind_speed_kmh` | `wind_speed_10m` | `km/h` | 10m wind speed |
| `wind_direction_deg` | `wind_direction_10m` | `degrees` | Meteorological wind direction (0–360) |
| `wind_gusts_kmh` | `wind_gusts_10m` | `km/h` | 10m wind gusts |
| `cloud_cover_pct` | `cloud_cover` | `%` | Total cloud cover |
| `visibility_m` | `visibility` | `m` | Horizontal visibility |
| `uv_index` | `uv_index` | `index` | Dimensionless UV index; preserved as `null` if unavailable |

---

## 4. Data Provenance & Safeguards
- **Tier & Label:** `data_tier: "remote_estimate"`, `data_label: "model_estimated_forecast"`.
- **Flags:** `is_physical_observation: false`, `is_official_warning: false`.
- **Attribution:** `"Weather data by Open-Meteo.com (CC-BY 4.0)"` and `"Geocoding data by Open-Meteo.com & GeoNames"`.
- **Null Preservation:** Missing or `NaN` values are preserved as `null` in JSON and never coerced to `0.0`.
- **Timestamp Handling:** All timestamps are normalized to `Asia/Colombo (+05:30)` ISO-8601. Open-Meteo's Forecast API does not expose an explicit NWP model-run timestamp; `retrieval_timestamp` records the exact fetch time, and `generation_time_ms` is preserved.

---

## 5. Geographic Validation
- `SriLankaBoundaryValidator` validates coordinates against `data/raw/administrative_boundaries/geojson_extracted/lka_admin0.geojson` (391-part MultiPolygon) using pure-Python ray-casting point-in-polygon with per-part bounding-box pre-filtering.
- When `lka_admin0.geojson` is absent (e.g., in slim Docker deployments that omit `data/raw/`), it falls back to `CONSERVATIVE_SL_COASTAL_POLYGON` (an 18-vertex non-rectangular polygon) and explicitly sets `is_verified_boundary: false` with a `limitation` note. It never uses a single rectangle or the Kalu Ganga basin polygon.

---

## 6. Caching Strategy
- **Forecast Cache:** `BoundedTTLCache(max_entries=500, ttl_seconds=2700, stale_ttl_seconds=8100)` keyed on `(grid_lat, grid_lon, forecast_hours)` snapped to a `0.05°` (~5.5 km) grid.
- **Geocoding Cache:** `BoundedTTLCache(max_entries=500, ttl_seconds=86400)` keyed on `(query.lower(), limit)`.
- **Guarantees:** Original `retrieval_timestamp` is always preserved on cache hits; errors are never cached; stale entries are only served on upstream failure within the 3-hour stale window and flagged `is_stale: true`.

---

## 7. Known Limitations
1. **Model Resolution:** Open-Meteo provides ~9–11 km NWP grid estimates, not point-scale physical weather station observations.
2. **Container Boundary Fallback:** If `data/raw/administrative_boundaries/geojson_extracted/lka_admin0.geojson` is not mounted/copied into a production container, boundary validation uses the 18-vertex conservative coastal polygon fallback, which may exclude small offshore islands or narrow coastal inlets.
3. **Frontend Debouncing:** Location search debouncing (e.g., 300–500 ms, ≥3 chars) must be implemented in the Stage 3 frontend UI.
