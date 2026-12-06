# ClimateGuard AI: Sri Lanka Weather Explorer & Journey Weather Intelligence — Feasibility Audit and Technical Design

**Date:** 2026-12-05  
**Status:** Feasibility Audit & Architecture Design (Pre-Implementation)  
**Scope:** Island-wide Sri Lanka Weather Explorer, 24-Hour Hourly Forecast, and Journey Weather Intelligence  

---

## Executive Summary

This document evaluates the feasibility of expanding **ClimateGuard AI** beyond its current 9-station Kalu Ganga basin prototype into an island-wide **Sri Lanka Weather Explorer** (Feature A) and **Journey Weather Intelligence** system (Feature B).

**Key Conclusion:**  
The existing weather data foundation (`OpenMeteoCollector`, `WeatherService`, `SQLiteWeatherRepository`, `MeteoWASConnector`, and `LeafletRiskMap`) provides a **strong architectural and scientific-integrity baseline** (strict `Asia/Colombo` timezone handling, explicit `NULL` vs `0.0` preservation, `MODEL_ESTIMATED` vs `OFFICIAL_ADVISORY` separation, and CC-BY 4.0 provenance). However, **it is NOT sufficient as-is** to support arbitrary Sri Lanka-wide coordinates, the 11 required surface/atmospheric variables, location search, road routing, or route-based temporal weather interpolation. Implementing Features A and B requires targeted extensions across data collection, ephemeral/TTL caching, geocoding, routing, API endpoints, and frontend UI components—without altering the existing Kalu Ganga flood/landslide risk engines.

---

## 1. Existing Capability Audit

An inspection of the current codebase reveals a tightly scoped prototype centered on 9 fixed reference locations in the Kalu Ganga basin (`KG-RAT`, `KG-ELL`, `KG-PUT`, `KG-MIL`, `KG-MAG`, `KG-KAL`, `KG-PEL`, `KG-KUR`, `KG-ELA`).

### 1.1 Open-Meteo Integration (`backend/src/data/open_meteo_collector.py`)
- **Current Scope:** `OpenMeteoCollector` queries `https://api.open-meteo.com/v1/forecast` (`OPEN_METEO_BASE_URL` in `backend/config.py`) exclusively for registered `station_id` keys in `KEY_MONITORING_STATIONS`.
- **Hourly Variables Requested:** Only `precipitation`, `rain`, `soil_moisture_0_to_1cm`, `soil_moisture_1_to_3cm`, `soil_moisture_3_to_9cm`, `soil_moisture_9_to_27cm`, and `temperature_2m`.
- **Gap for Feature A/B:** Missing 10 of the 11 required explorer/journey variables (`apparent_temperature`, `relative_humidity_2m`, `precipitation_probability`, `wind_speed_10m`, `wind_direction_10m`, `wind_gusts_10m`, `cloud_cover`, `visibility`, `weather_code`, and `uv_index`). Arbitrary `(lat, lon)` queries are not exposed; `fetch_raw_payload(station_id)` raises `KeyError` if `station_id` is not in `KEY_MONITORING_STATIONS`.
- **Strengths to Reuse:** Strict `COLOMBO_TZ = timezone(timedelta(hours=5, minutes=30))` alignment, `DataFetchError` propagation without silent zero-fill, `DataCatalog` SHA-256 payload auditing, and explicit CC-BY 4.0 attribution.

### 1.2 `WeatherService` & Official Meteo Connector
- **`WeatherService` (`backend/src/services/weather_service.py`):** Orchestrates `OpenMeteoCollector` → `SQLiteWeatherRepository` → `DataQualityValidator` → `CausalFeatureEngineer`. Strictly separates `is_forecast=False` (past/current) from `is_forecast=True` (future) and computes freshness (`fresh`, `aging`, `stale`, `future_timestamp`, `unavailable`) using `CG_WEATHER_STALE_HOURS` (default `3.0`). However, all public methods (`collect_station`, `get_station_weather_detail`, `get_station_forecast`) are hard-bound to `KEY_MONITORING_STATIONS`.
- **`MeteoWASConnector` (`backend/src/notifications/meteo_connector.py`):** Already implements a backend-only client for the Sri Lanka Department of Meteorology Weather Advisory System (`https://was.meteo.gov.lk/api/warnings` and `/warnings/changes`) using `X-API-Key` (`METEO_WAS_API_KEY`), respecting a `60.0` second minimum poll interval and normalizing bulletins into `OfficialWarningRecord` (`VERIFIED_OFFICIAL_BULLETIN`) with `affected_districts` and `affected_dsds`.
  - **Gap:** `MeteoWASConnector` is currently wired to the notification/warning subsystem rather than a fast cached advisory lookup by district/corridor for Journey Weather Intelligence.

### 1.3 Weather Database Schema (`backend/src/data/weather_repository.py`)
- **`weather_observations` table:** Keyed by `UNIQUE(station_id, observation_timestamp)`. Stores only `precipitation_mm`, `rain_mm`, 4 soil moisture layers, and `temperature_2m_c`.
- **Gap:** Not suitable for caching arbitrary-coordinate 13-variable forecasts across all of Sri Lanka without schema bloat or polluting the 9-station historical/causal feature store. Arbitrary-coordinate explorer and journey forecasts should use a dedicated TTL cache (in-memory + optional lightweight SQLite cache table) rather than `weather_observations`.

### 1.4 Existing Weather API Routes (`backend/src/api/v1/weather_routes.py`)
- Exposes `/api/v1/weather/summary`, `/stations`, `/stations/{station_id}`, `/history/{station_id}`, `/forecast/{station_id}`, `/status`, and admin-only `POST /collect`.
- **Gap:** No endpoints for location search, arbitrary `(lat, lon)` weather/24h forecast, road routing, or journey weather reports.

### 1.5 Existing Nine Reference Locations & GIS Utilities
- **`backend/config.py`:** Defines `KALU_GANGA_BBOX` (`lon: 79.90–80.70`, `lat: 6.40–6.95`) and `KEY_MONITORING_STATIONS` (9 approximate town coordinates in Ratnapura & Kalutara).
- **`backend/src/data/elevation_service.py`:** Provides reusable `validate_coordinates(lat, lon)` and `haversine_distance_km(lat1, lon1, lat2, lon2)` (pure Python `math`, zero heavy GIS dependencies).
- **`backend/src/gis/study_area_validator.py` & `spatial_processor.py`:** Focused on Kalu Ganga DEM/GeoJSON validation; optional `shapely`/`pyproj`/`rasterio` are **not** installed in the production Docker image.

### 1.6 Frontend Weather Pages & Map Components
- **`frontend/src/components/LeafletRiskMap.tsx`:** Uses `react-leaflet` (`^5.0.0`) + `leaflet` (`^1.9.4`) with OpenStreetMap `TileLayer`, `MapClickHandler` (`useMapEvents`), `CircleMarker`, `GeoJSON`, and fullscreen toggle. Currently hardcodes `KALU_GANGA_BOUNDS` and `DEFAULT_CENTER = [6.67, 80.3]`.
- **`frontend/src/components/WeatherMonitoringSection.tsx`:** Displays basin summary, 9-station selector, and `DataLabelPill` (`model_estimated`, `forecast`, `historical`, `synthetic`, `unavailable`).
- **`frontend/src/components/AppShell.tsx`:** Sidebar navigation (`NAV_ITEMS`) has `/`, `/risk-map`, `/flood-assessment`, `/landslide-assessment`, `/rainfall-analytics`, `/warning-centre`, `/notifications`, `/data-sources`, `/about`, `/assistant`. No Weather Explorer or Journey Intelligence routes exist yet.

### 1.7 Dependencies & Docker Configuration
- **`backend/requirements.txt`:** Minimal footprint (`fastapi`, `uvicorn`, `pydantic`, `requests`, `httpx`, `numpy`, `pytest`). Note: `httpx>=0.27.0` is already installed and supports async HTTP requests + connection pooling.
- **`backend/Dockerfile` & `render.yaml`:** Deployed on Render Free Tier (`plan: free`, `python:3.12-slim`, 512 MB RAM, ephemeral filesystem, sleeps after inactivity). Heavy local GIS/routing binaries (like a self-hosted OSRM C++ engine with Sri Lanka OSM graph) **cannot** fit comfortably alongside FastAPI on a 512 MB free-tier container.

---

## 2. Dataset and API Sufficiency Assessment

| Capability | Candidate Source | Sufficiency | Usage Conditions, Attribution & Rate Limits | Reliability & Caveats |
| :--- | :--- | :--- | :--- | :--- |
| **Coordinate Weather & 24h Forecast** | **Open-Meteo Forecast API** (`https://api.open-meteo.com/v1/forecast`) | **Sufficient** (all 11 variables supported) | Free for non-commercial/research use (`600 req/min`, `5,000 req/hr`, `10,000 req/day` per IP). Commercial use requires paid plan (`customer-api.open-meteo.com`). **CC-BY 4.0** attribution required (`Weather data by Open-Meteo.com`). | High reliability; supports **multi-coordinate batching** (`latitude=lat1,lat2&longitude=lon1,lon2`). Requests with >10 variables count fractionally as multiple calls. Provides NWP model estimates, **not** physical gauge observations. |
| **Location Search (Geocoding)** | **Open-Meteo Geocoding API** (`https://geocoding-api.open-meteo.com/v1/search`) + **Nominatim** (`nominatim.openstreetmap.org`) fallback | **Sufficient with guardrails** | Open-Meteo Geocoding supports `countryCode=LK`, `count`, `language=en`. **Nominatim** strictly enforces **max 1 req/sec**, requires custom `User-Agent`, and **strictly prohibits live keystroke autocomplete**. | Open-Meteo Geocoding is fast for cities/towns; Nominatim/Photon covers smaller Sri Lankan localities/POIs. Backend must debounce, require submit/explicit search (or ≥3 chars + 500ms debounce to backend cache, never hitting Nominatim per keystroke). |
| **Interactive Map Tiles** | **OpenStreetMap Standard Tiles** (`tile.openstreetmap.org`) | **Sufficient** | ODbL attribution (`© OpenStreetMap contributors`) required. Tile Usage Policy prohibits bulk scraping/pre-fetching and requires caching headers. | Already used in `LeafletRiskMap.tsx`. |
| **Road Routing & Geometry** | **OpenRouteService (ORS) Directions V2** (`driving-car`) vs **OSRM Demo** (`router.project-osrm.org`) | **ORS Sufficient; OSRM Demo Insufficient for Prod** | **OSRM Demo** (`router.project-osrm.org`) is explicitly **not for production** (~1 req/s, no SLA). **OpenRouteService Free Tier** allows **2,000 req/day**, **40 req/min**, up to 50 waypoints, 6,000 km (`driving-car`), with `OPENROUTESERVICE_API_KEY`. | **Recommendation:** Use **OpenRouteService Directions V2** as primary routing provider (with `OSRM` behind a `RoutingProvider` interface for local dev/fallback). |
| **Official Weather Advisories** | **Sri Lanka Dept. of Meteorology WAS API** (`https://was.meteo.gov.lk/api`) | **Sufficient (when key configured)** | Backend-only `X-API-Key` (`METEO_WAS_API_KEY`), **120 req/60s** limit (already guarded by 60s poll interval in `MeteoWASConnector`). | If `METEO_WAS_API_KEY` is unset or API fails, system must report advisory status as `unavailable`—**never** claim "no warnings" or invent warnings. |

### Open-Meteo Variable Mapping (11 Required Variables)
All 11 required variables are available in Open-Meteo's `hourly` (and `current`) parameters:
1. Temperature → `temperature_2m` (°C)
2. Apparent temperature → `apparent_temperature` (°C)
3. Relative humidity → `relative_humidity_2m` (%)
4. Rainfall → `rain` (mm) and `precipitation` (mm; total liquid equivalent)
5. Precipitation probability → `precipitation_probability` (%) — *may be `null` for some model runs/hours; preserve `null`*
6. Wind speed & direction → `wind_speed_10m` (km/h or m/s; specify `wind_speed_unit=kmh`), `wind_direction_10m` (°)
7. Wind gusts → `wind_gusts_10m` (km/h)
8. Cloud cover → `cloud_cover` (%)
9. Visibility → `visibility` (m; convert to km in API response if desired, keeping unit explicit)
10. Weather condition → `weather_code` (WMO 4677 code → mapped to human-readable label)
11. UV index → `uv_index` (dimensionless; may be `null` in some regions/runs; preserve `null`)

### Scientific Distinction: Model Forecasts vs. Official Observations vs. Official Advisories
- **Open-Meteo outputs** (`data_tier: "remote_estimate"`, `provenance: "model_estimated"`): Numerical Weather Prediction (NWP) gridded forecasts (~9–11 km resolution depending on underlying model blend). They are **not** physical weather station measurements.
- **Sri Lanka Dept. of Meteorology (`was.meteo.gov.lk`)** (`data_tier: "official_advisory"`): Authoritative national bulletins/warnings. Kept in a **separate** response object and UI panel from Open-Meteo forecasts.

---

## 3. Proposed Architecture

The new capabilities will be built as **parallel, decoupled modules** alongside the existing Kalu Ganga risk assessment pipeline, sharing only low-level utilities (`COLOMBO_TZ`, `elevation_service.validate_coordinates`, `elevation_service.haversine_distance_km`, and `MeteoWASConnector`).

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          Frontend (Next.js 15)                          │
│  /weather-explorer (Feature A)         /journey-weather (Feature B)     │
│  - SriLankaWeatherMap (Leaflet)        - Route Planner Form             │
│  - SearchBar + 24h Hourly Charts       - Route & Checkpoint Map         │
│  - Official Advisories Banner          - Journey Timeline & Report      │
└────────────────────────────┬───────────────────────────┬────────────────┘
                             │ HTTPS (JSON)              │
┌────────────────────────────▼───────────────────────────▼────────────────┐
│                       FastAPI Backend (/api/v1)                         │
│  weather_explorer_routes.py            journey_routes.py                │
├────────────────────────────────────────┬────────────────────────────────┤
│       WeatherExplorerService           │    JourneyWeatherService       │
│  - Sri Lanka bounds validation         │  - Route calculation (ORS/OSRM)│
│  - Coordinate grid snapping (0.05°)    │  - Checkpoint sampling algo    │
│  - 24h Open-Meteo forecast fetch       │  - Batch Open-Meteo fetch      │
│  - Official advisory district lookup   │  - Route-wide report builder   │
├────────────────┬───────────────────────┴───────┬────────────────────────┤
│ GeocodingClient│  OpenMeteoExplorerClient      │  RoutingClient         │
│ (OM Geo + Nom.)│  (httpx async + batch coords) │  (ORS v2 / OSRM dev)   │
└───────┬────────┴───────────────┬───────────────┴──────────┬─────────────┘
        │                        │                          │
┌───────▼────────────────────────▼──────────────────────────▼─────────────┐
│             In-Memory TTL Cache + SQLite Ephemeral Cache                │
│  - Geocode Cache (24h TTL)   - Forecast Grid Cache (30-60m TTL)         │
│  - Route Geometry Cache (6h) - Meteo WAS Advisory Cache (5m TTL)        │
└─────────────────────────────────────────────────────────────────────────┘
```

### Key Architectural Boundaries
1. **No Coupling to Flood/Landslide Risk Engines:** `FloodRiskEngine` and `LandslideRiskEngine` are **not** invoked for Weather Explorer or Journey Weather Intelligence. Risk scores are never substituted for weather forecasts.
2. **Sri Lanka Geographic Guardrail:** Arbitrary coordinates are validated against Sri Lanka's bounding box (`lat: [5.85, 9.90]`, `lon: [79.50, 81.95]`) with a clear `400/422` error if outside Sri Lanka.
3. **Async I/O (`httpx.AsyncClient`):** New external clients use `httpx` (already in `requirements.txt`) with configurable timeouts (`8.0s`) and connection pooling so concurrent explorer/journey requests do not block FastAPI's event loop.

---

## 4. UI/UX Design

### 4.1 Navigation Integration (`AppShell.tsx`)
Add two top-level navigation items:
- **Weather Explorer** (`/weather-explorer`) — Island-wide map + 24h forecast.
- **Journey Weather** (`/journey-weather`) — Route planner + checkpoint weather intelligence.

### 4.2 Feature A: Sri Lanka Weather Explorer (`/weather-explorer`)
- **Interactive Map (`SriLankaWeatherMap.tsx`):**
  - Default bounds centered on Sri Lanka (`[[5.85, 79.5], [9.9, 81.95]]`, center `[7.8731, 80.7718]`, zoom `7–8`).
  - Click anywhere inside Sri Lanka to drop a pin and trigger forecast retrieval for `(lat, lon)`.
  - Optional toggle to overlay the 9 Kalu Ganga reference stations for context.
- **Location Search Bar:**
  - Explicit search input ("Search city, town, or locality in Sri Lanka…") with submit button / debounced dropdown (≥3 chars, querying backend `/api/v1/locations/search`).
  - Clicking a result pans/zooms the map and loads its forecast.
- **Current Snapshot & 24-Hour Hourly Forecast Panel:**
  - Header showing resolved locality/coordinates, `Asia/Colombo (+05:30)` timestamp, `Model-Estimated NWP Forecast` badge, forecast generation timestamp, and stale-data warning if cached > 60 min.
  - Summary cards for Temperature, Apparent Temp, Humidity, Rain (1h & 24h total), Wind (speed, direction arrow, gusts), Cloud Cover, Visibility, UV Index, and WMO Weather Condition icon/label.
  - **24-Hour Hourly Table / Chart:** Scrollable 24-hour timeline showing all 11 variables per hour. Unavailable fields (e.g., `precipitation_probability` or `uv_index` if `null`) explicitly render `"Unavailable"` — never `0`.
- **Separate Official Advisories Card:**
  - Displays active Sri Lanka Dept. of Meteorology (`was.meteo.gov.lk`) advisories if available, or an explicit `"Official advisory feed unavailable / not configured"` notice if `METEO_WAS_API_KEY` is absent or unreachable.
- **Footer Attribution:** Visible `Weather data by Open-Meteo.com (CC-BY 4.0)` and `© OpenStreetMap contributors`.

### 4.3 Feature B: Journey Weather Intelligence (`/journey-weather`)
- **Journey Input Panel:**
  - **Origin** & **Destination** (searchable locality inputs or "Pick on Map" toggle).
  - **Departure Date & Time** (defaults to current `Asia/Colombo` time; constrained to the next 7 days where Open-Meteo hourly forecasts exist).
  - **Travel Mode:** `Driving` (initial release; selector structured for future modes).
- **Interactive Route Map:**
  - Renders the road route polyline in neutral slate/blue.
  - Plots **Weather Checkpoints** along the route as clickable markers color-coded by forecast rainfall intensity / condition (e.g., Clear, Light Rain, Moderate/Heavy Rain, Unavailable).
  - Clicking a checkpoint marker opens a popup with its estimated arrival time (`+05:30`), distance from origin, and forecast variables.
- **Journey Weather Report Panel:**
  - **Route Summary:** Total distance (km), estimated driving duration, departure & arrival times (`+05:30`), number of checkpoints, max forecast rain rate, temperature range, max wind gusts, and minimum visibility.
  - **Checkpoint-by-Checkpoint Timeline:** Chronological cards for Origin → Checkpoint 1..N → Destination, each showing ETA, coordinates, rainfall, precipitation probability, temperature, wind, visibility, and weather condition.
  - **Official Advisories Section (Separate):** Lists any active Dept. of Meteorology warnings intersecting districts/provinces along the route, clearly separated from Open-Meteo checkpoint forecasts.
  - **Scientific Caveat Banner:** Explicitly states that checkpoint weather represents **NWP model estimates at the estimated arrival hour**, not observed measurements, and that conditions between checkpoints may vary.

---

## 5. Proposed Backend Endpoints

All endpoints live under `/api/v1` and return `Asia/Colombo (+05:30)` ISO-8601 timestamps.

### 5.1 Location Search
`GET /api/v1/locations/search?q={query}&limit={1..10}`
- **Response (`200 OK`):**
  ```json
  {
    "query": "Kandy",
    "country_filter": "LK",
    "count": 2,
    "results": [
      {
        "name": "Kandy",
        "admin1": "Central Province",
        "district": "Kandy",
        "latitude": 7.2906,
        "longitude": 80.6337,
        "source": "open-meteo-geocoding"
      }
    ],
    "attribution": "Geocoding by Open-Meteo / OpenStreetMap"
  }
  ```

### 5.2 Arbitrary-Coordinate Current + 24-Hour Forecast (Feature A)
`GET /api/v1/weather/explore?lat={float}&lon={float}&hours={1..48}` (default `hours=24`)  
*(Also aliased/split if needed as `/api/v1/weather/forecast/point` for 24h series.)*
- **Validation:** `lat` in `[5.85, 9.90]`, `lon` in `[79.50, 81.95]`. Returns `400` if outside Sri Lanka.
- **Response (`200 OK`):**
  ```json
  {
    "location": {
      "requested_lat": 7.2906,
      "requested_lon": 80.6337,
      "grid_lat": 7.25,
      "grid_lon": 80.625,
      "timezone": "Asia/Colombo"
    },
    "provenance": {
      "data_tier": "remote_estimate",
      "data_label": "model_estimated_forecast",
      "source": "Open-Meteo NWP Forecast API",
      "attribution": "Weather data by Open-Meteo.com (CC-BY 4.0)",
      "generated_at": "2026-12-05T10:35:00+05:30",
      "cache_status": "hit",
      "is_stale": false,
      "disclaimer": "Model-estimated forecast, NOT a physical station observation or guaranteed condition."
    },
    "current_hour": {
      "timestamp": "2026-12-05T10:00:00+05:30",
      "temperature_c": 26.4,
      "apparent_temperature_c": 28.9,
      "relative_humidity_pct": 78,
      "precipitation_mm": 0.4,
      "rain_mm": 0.4,
      "precipitation_probability_pct": 45,
      "wind_speed_kmh": 11.2,
      "wind_direction_deg": 235,
      "wind_gusts_kmh": 22.0,
      "cloud_cover_pct": 68,
      "visibility_m": 18500,
      "weather_code": 61,
      "weather_condition": "Slight rain",
      "uv_index": 5.2
    },
    "hourly_forecast_24h": [ /* 24 objects with identical schema */ ],
    "official_advisories": {
      "status": "available",
      "source": "Department of Meteorology, Sri Lanka (was.meteo.gov.lk)",
      "active_warnings": []
    }
  }
  ```

### 5.3 Route Calculation
`POST /api/v1/journey/route`
- **Request:** `{ "origin": {"lat": 6.9271, "lon": 79.8612, "name": "Colombo"}, "destination": {"lat": 7.2906, "lon": 80.6337, "name": "Kandy"}, "travel_mode": "driving" }`
- **Response (`200 OK`):** Returns route `distance_km`, `duration_minutes`, `geometry_geojson` (`LineString`), `routing_provider`, and `attribution`.

### 5.4 Weather Forecast Along a Route & Journey Report (Feature B)
`POST /api/v1/journey/report` *(combines route calculation + checkpointing + batch weather + advisory matching in one round-trip, plus `POST /api/v1/journey/route-weather` if checkpoint weather is requested for a pre-computed route)*
- **Request:**
  ```json
  {
    "origin": { "lat": 6.9271, "lon": 79.8612, "name": "Colombo" },
    "destination": { "lat": 7.2906, "lon": 80.6337, "name": "Kandy" },
    "departure_time": "2026-12-05T14:00:00+05:30",
    "travel_mode": "driving"
  }
  ```
- **Response (`200 OK`):**
  - `journey_summary`: `total_distance_km`, `estimated_duration_minutes`, `departure_time`, `estimated_arrival_time`, `checkpoint_count`, `max_hourly_rain_mm`, `min_temp_c`, `max_temp_c`, `max_wind_gusts_kmh`, `min_visibility_m`, `summary_caveat`.
  - `route_geometry`: GeoJSON `LineString` (WGS84).
  - `checkpoints`: Ordered list of `{ checkpoint_index, label, lat, lon, distance_from_origin_km, eta_timestamp, forecast_hour_matched, weather: { ... }, data_label: "model_estimated_forecast" }`.
  - `official_advisories`: `{ status, retrieved_at, matching_warnings: [...] }` (kept strictly separate from `checkpoints`).
  - `provenance`: `{ routing_source, weather_source, attribution, generated_at, stale_checkpoints_count }`.

### 5.5 Error Handling & Stale-Data Indicators
- Upstream timeouts/429s/5xx return structured `502 Bad Gateway` or `503 Service Unavailable` with `ErrorResponse`—never synthetic fallback data.
- If a cached forecast is served beyond its soft TTL (e.g. > 60 min) during an upstream outage (stale-while-error up to 3 hours), `is_stale: true` and `age_minutes` are returned so the UI displays a prominent stale-data banner.

---

## 6. Route Checkpoint and Arrival-Time Algorithm

To avoid both excessive Open-Meteo calls and misleadingly sparse sampling across Sri Lanka's varied microclimates (e.g., coastal Colombo → wet-zone lowlands → central highlands), the algorithm uses a **distance-and-time hybrid sampler**:

1. **Obtain Route Geometry & Step Durations:**
   - Request route from OpenRouteService (`driving-car`) with `geometry=true` (GeoJSON `LineString`) and leg/step durations.
   - Let vertices be $P_0, P_1, \dots, P_M$. Compute cumulative haversine distance $D_i$ (km) at each vertex $P_i$ using `elevation_service.haversine_distance_km`.
2. **Estimate Cumulative Time at Each Vertex:**
   - If step-level durations are available, assign proportional time along each step's vertices. Otherwise, interpolate $T_i = T_{\text{total}} \times (D_i / D_{\text{total}})$.
3. **Select Meaningful Checkpoints:**
   - Always include **Origin** ($P_0$, $d=0, t=0$) and **Destination** ($P_M$, $d=D_{\text{total}}, t=T_{\text{total}}$).
   - Determine target spacing $\Delta d$:
     - Short trips ($\le 40\text{ km}$): $\Delta d = 10\text{ km}$
     - Medium trips ($40\text{–}150\text{ km}$): $\Delta d = 20\text{ km}$
     - Long trips ($> 150\text{ km}$): $\Delta d = \max(25\text{ km}, D_{\text{total}} / 12)$ (caps intermediate checkpoints so total checkpoints $\le 15$, keeping Open-Meteo batch requests compact).
   - Walk vertices $P_0 \dots P_M$; whenever cumulative distance since the last checkpoint reaches $\Delta d$ **or** elapsed driving time since the last checkpoint reaches $30\text{ min}$, linearly interpolate a checkpoint along segment $(P_{k-1}, P_k)$ and record its `(lat, lon, distance_km, eta_dt)`.
4. **Snap ETA to Hourly Forecast Slot (`Asia/Colombo`):**
   - Convert `eta_dt` to `COLOMBO_TZ` (`+05:30`).
   - Snap to the nearest forecast hour: if `minute >= 30`, round up to the next hour; else floor to the current hour (`forecast_hour_matched`).
   - **Rule:** Do **not** linearly interpolate rainfall or weather codes between two hours (which creates synthetic values); instead, report the exact NWP hourly slot for `forecast_hour_matched` and expose both `eta_timestamp` and `forecast_hour_matched`.
5. **Batch Weather Retrieval:**
   - Deduplicate checkpoint coordinates snapped to the `0.05°` cache grid (~5.5 km).
   - Fetch uncached grid cells in **one** Open-Meteo multi-coordinate HTTP request (`latitude=lat1,lat2,...&longitude=lon1,lon2,...`), then map each checkpoint to its matched hourly record.

---

## 7. Caching Strategy

Given Render Free Tier's 512 MB RAM and ephemeral disk, caching should be **lightweight, bounded, and multi-layered**:

| Cache Layer | Key | TTL | Storage | Rationale |
| :--- | :--- | :--- | :--- | :--- |
| **Forecast Grid Cache** | `round(lat / 0.05) * 0.05, round(lon / 0.05) * 0.05` (~5.5 km grid, finer than Open-Meteo's ~9–11 km grid) | **45 min** soft TTL (serve stale with `is_stale=true` up to **3 hours** on upstream error) | In-memory bounded LRU (`max_entries=500`) + optional SQLite `forecast_cache` table | Prevents duplicate Open-Meteo calls when users click nearby points or travel overlapping highway corridors (e.g., Colombo–Kandy). |
| **Geocoding Cache** | Normalized `(query.lower().strip(), country="LK")` | **24 hours** | In-memory LRU (`max_entries=500`) | Protects Nominatim's 1 req/sec limit and speeds up repeated city searches. |
| **Route Geometry Cache** | `(round(orig, 4), round(dest, 4), mode)` | **6 hours** | In-memory LRU (`max_entries=200`) | Preserves OpenRouteService's 2,000 req/day quota when users adjust departure time on the same origin/destination. |
| **Meteo WAS Advisory Cache** | `"active_warnings_lk"` | **5 minutes** | In-memory TTL | Respects `was.meteo.gov.lk` 60s poll interval while keeping advisories near-real-time across concurrent users. |

---

## 8. Data Provenance and Limitations

1. **Model-Estimated Forecasts Only:** All Open-Meteo outputs must carry `data_tier: "remote_estimate"` and `provenance: "model_estimated"`. They are NWP grid estimates (~9–11 km), not physical rain-gauge or anemometer readings, and must never be presented as guaranteed weather.
2. **Null Preservation:** Missing variables (e.g., `precipitation_probability`, `uv_index`, `visibility`) must remain `null` in JSON and render as `"Unavailable"` in the UI—**never** coerce `null` to `0.0` (especially for rainfall).
3. **No Fabricated Intermediate Observations:** Checkpoint weather is queried for actual checkpoint coordinates at the estimated arrival hour; no synthetic observations or interpolated rainfall values are generated between hours or stations.
4. **Strict Separation of Official Advisories:** Dept. of Meteorology (`was.meteo.gov.lk`) warnings are never merged with, overwritten by, or inferred from Open-Meteo forecasts. If `METEO_WAS_API_KEY` is missing or the API fails, the UI must state that official advisories could not be verified—never invent warnings or claim "all clear".
5. **No Flood/Landslide Score Substitution:** Existing Kalu Ganga flood/landslide risk scores are excluded from Weather Explorer and Journey Weather Intelligence.
6. **Spatial & Temporal Caveats:** Road-segment weather between checkpoints is not claimed to be uniform; Sri Lanka's convective/orographic rainfall can vary sharply over <5 km and <30 min. Traffic delays or road closures are not modeled in driving ETAs.

---

## 9. API Cost and Usage Considerations

- **Open-Meteo:** Free tier (`10,000 calls/day`, `5,000/hr`, `600/min`) is sufficient for research/prototype traffic if grid caching (`0.05°`, 45 min TTL) and multi-coordinate batching are used. *Note:* Requesting 13 hourly variables counts fractionally as >1 call per coordinate in Open-Meteo's quota accounting, making grid caching essential. Commercial deployment of ClimateGuard AI would require an Open-Meteo paid plan (`customer-api.open-meteo.com`).
- **OpenRouteService:** Free Standard Plan (`2,000 req/day`, `40 req/min`) is sufficient for prototype journey planning with a 6-hour route cache. Requires free API key registration (`OPENROUTESERVICE_API_KEY`).
- **Geocoding (Open-Meteo + Nominatim):** Open-Meteo Geocoding is free for non-commercial use; Nominatim requires strict ≤1 req/sec rate limiting (enforced via an `asyncio` token bucket in the backend) and **must not** be wired to un-debounced keystroke autocomplete.
- **Map Tiles (OSM):** Free under Tile Usage Policy; client-side Leaflet caching + no bulk pre-fetching.
- **Hosting (Render Free Tier):** 512 MB RAM and ephemeral disk mean in-memory bounded caches are preferred over large disk stores; cold starts (~30–60s) will clear in-memory caches, so `httpx` timeouts and graceful error handling are critical.

---

## 10. Implementation Stages and Tests

### Stage 1: Backend Core Clients & Caching
- Implement `TTLCache` utility, `OpenMeteoExplorerClient` (13 variables + multi-coordinate batching + WMO code mapper), `GeocodingClient` (Open-Meteo Geocoding + rate-limited Nominatim fallback), and `RoutingClient` (OpenRouteService v2 + OSRM dev fallback).
- **Tests:** Unit tests with mocked `httpx` responses verifying `null` preservation, `Asia/Colombo` timezone alignment, Sri Lanka bounding-box rejection, and Nominatim 1 req/s rate limiting.

### Stage 2: Explorer & Journey Services + API Routes
- Implement `WeatherExplorerService`, `JourneyWeatherService` (checkpoint & ETA algorithm), `AdvisoryLookupService` (wrapping `MeteoWASConnector` with 5-min cache), and FastAPI routes (`/locations/search`, `/weather/explore`, `/journey/route`, `/journey/report`).
- **Tests:** Contract tests via FastAPI `TestClient` for schema validation, stale-cache flags, upstream `502/503` error propagation (verifying no synthetic fallback), and checkpoint spacing/ETA math.

### Stage 3: Frontend Weather Explorer & Journey Intelligence
- Build `SriLankaWeatherMap` (island-wide bounds, click-anywhere, route & checkpoint layers), `/weather-explorer` page (search, 24h hourly table/chart, 11 variables, CC-BY 4.0 & OSM attribution), and `/journey-weather` page (origin/destination/departure form, route map, checkpoint timeline, separate official advisories panel).
- **Tests:** TypeScript `tsc --noEmit`, ESLint, and component rendering tests verifying `"Unavailable"` rendering for `null` fields and clear separation of official advisories.

---

## 11. Conclusion: Foundation Sufficiency & Required Components

**Is the existing weather data foundation sufficient?**  
**No—not on its own, though it is a solid foundation to build upon.** The existing system is hard-wired to 9 fixed Kalu Ganga stations, fetches only precipitation, temperature, and soil moisture, stores data in a station-centric SQLite schema, and has no geocoding or road-routing capability.

**Additional Components Required:**
1. **Backend:**
   - `OpenMeteoExplorerClient` supporting arbitrary `(lat, lon)` + multi-coordinate batching for all 11 required weather variables.
   - `GeocodingClient` (`Open-Meteo Geocoding` + rate-limited `Nominatim` fallback) for Sri Lanka-wide locality search.
   - `RoutingClient` (`OpenRouteService Directions V2` with `OPENROUTESERVICE_API_KEY`, plus `OSRM` dev adapter).
   - `JourneyWeatherService` implementing the distance/time checkpointing and `Asia/Colombo` ETA hour-snapping algorithm.
   - `TTLCache` layer (grid-snapped forecasts, geocoding, routes, and 5-minute `MeteoWASConnector` advisory cache).
   - New FastAPI router(s) for `/locations/search`, `/weather/explore`, `/journey/route`, and `/journey/report`.
2. **Frontend:**
   - Island-wide `SriLankaWeatherMap` component supporting click-anywhere selection, route polylines, and color-coded checkpoint markers.
   - `/weather-explorer` page (location search + 24-hour 11-variable hourly forecast + separate advisories).
   - `/journey-weather` page (origin/destination/departure planner + route map + checkpoint report).
3. **Configuration / Secrets:**
   - `OPENROUTESERVICE_API_KEY` environment variable for production road routing (plus existing `METEO_WAS_API_KEY` for official advisories).
