# ClimateGuard AI: Journey Weather Intelligence — Architecture, Data Sufficiency & Technical Feasibility Audit

**Date:** 2026-12-05  
**Status:** Architecture & Feasibility Audit (Pre-Implementation)  
**Scope:** Sri Lanka Road Journey Weather Intelligence (`/journey-weather`, `POST /api/v1/journey/route`, `POST /api/v1/journey/report`)  

---

## Executive Summary & Recommendation

**Can implementation safely begin?**  
**Yes — with one prerequisite:** registering an `OPENROUTESERVICE_API_KEY` (OpenRouteService Free Standard Plan or Collaborative/Humanitarian Plan) and keeping the feature scoped to **non-commercial research/demonstration use** under Open-Meteo and OpenRouteService free-tier terms.

All meteorological, geocoding, boundary-validation, and caching primitives built for the **Sri Lanka Weather Explorer** are directly reusable. No new database persistence (`JourneyWeatherRepository`) is required for the MVP; bounded in-memory TTL caching is sufficient and respects Render Free Tier's `512 MiB` memory limit.

---

## 1. Existing Architecture & Reusable Components

| Existing Module | Reusable Capability | Role in Journey Weather |
| :--- | :--- | :--- |
| `backend/src/data/open_meteo_explorer_client.py` | `OpenMeteoExplorerClient.fetch_multi_point_forecasts()` | Batched, grid-snapped (`0.05°`) multi-coordinate Open-Meteo retrieval for all 13 hourly variables, `Asia/Colombo` normalization, null preservation, retry, and stale-while-error handling. |
| `backend/src/data/geocoding_client.py` | `OpenMeteoGeocodingClient.search_locations()` | Sri Lanka (`countryCode=LK`) origin/destination/stop search with ambiguity detection and 24-hour cache. |
| `backend/src/gis/sri_lanka_boundary_validator.py` | `SriLankaBoundaryValidator.validate()` | Verifies origin, destination, and optional stops lie on Sri Lankan land territory (`admin0_multipolygon` / `admin0_simplified_multipolygon`). |
| `backend/src/data/ttl_cache.py` | `BoundedTTLCache`, `snap_coordinates_to_grid` | Reusable for 6-hour route geometry caching and 5-minute Dept. of Meteorology advisory caching. |
| `backend/src/data/elevation_service.py` | `elevation_service.haversine_distance_km()` | Pure-Python geodesic distance along route vertices without adding `shapely`/`pyproj` to Docker. |
| `backend/src/notifications/meteo_connector.py` | `MeteoWASConnector` | Backend-only polling of Sri Lanka Dept. of Meteorology (`was.meteo.gov.lk`) for **separate** official advisories. |
| `frontend/src/components/SriLankaWeatherMap.tsx` | Leaflet map + OSM tiles + `isolate z-0` stacking | Pattern/base for `SriLankaJourneyMap.tsx` (adding GeoJSON `LineString` route & checkpoint markers). |

---

## 2. Routing Provider Investigation

| Provider | Sri Lanka Coverage & Features | Auth, Quotas & Terms | Verdict |
| :--- | :--- | :--- | :--- |
| **OpenRouteService (ORS) Directions V2** (`POST /v2/directions/driving-car/geojson`) | Full OSM Sri Lanka road network; returns GeoJSON `LineString`, total `distance` (m), total `duration` (s), per-segment metrics, and `steps[]` with `distance`, `duration`, and `way_points` vertex indices. | Requires `OPENROUTESERVICE_API_KEY`. Free Tier: **2,000 req/day**, **40 req/min**, max 50 waypoints, max 6,000 km. Free tier is for dev/personal/non-commercial; paid or Collaborative/Humanitarian plan required for commercial/scaled use. Attribution: `© openrouteservice.org \| OpenStreetMap contributors`. | **Recommended Primary Provider** (behind `RoutingProvider` abstraction). |
| **OSRM Public Demo** (`router.project-osrm.org`) | Sri Lanka OSM routing. | Strictly non-production demo (~1 req/s, no SLA). | **Rejected for production.** |
| **Self-Hosted OSRM / ORS** | Full control, no external quotas. | Requires >1–2 GB RAM + OSM graph builds. | **Infeasible** on Render Free Tier (`512 MiB` RAM). |

**Abstraction:** Define a `RoutingProvider` interface (`calculate_route(waypoints, profile="driving-car") -> RouteResult`) so ORS can be swapped later without touching `JourneyWeatherService`.

---

## 3. Journey Planning Input Model & Edge Cases

### Input Model
- `origin`: `{ latitude, longitude, name? }`
- `destination`: `{ latitude, longitude, name? }`
- `stops` (optional): List of `{ latitude, longitude, name? }`, capped at **5** intermediate stops.
- `departure_time`: ISO-8601 timestamp normalized to `Asia/Colombo (+05:30)` (defaults to current Colombo hour).
- `travel_mode`: `Literal["driving"]` (initial release).

### Edge-Case Handling
1. **Invalid / Out-of-Sri-Lanka Coordinates:** Validated via `SriLankaBoundaryValidator`; returns `HTTP 400` if any waypoint is in the ocean or outside Sri Lanka.
2. **Ambiguous Locations:** Resolved upfront in the UI via `GET /api/v1/locations/search` (`is_ambiguous: true` forces explicit user selection before routing).
3. **Unavailable Routes / Provider Failures:** Returns `HTTP 422/502` with explicit `ErrorResponse`; never fabricates a straight-line route.
4. **Multiple Routes:** Request primary fastest route (`alternative_routes` can be added later); clearly note that only the selected route is evaluated.
5. **Departure Outside Forecast Horizon:** Open-Meteo hourly forecasts extend up to **16 days** (`forecast_days <= 16`, default 7). To maintain reasonable NWP forecast utility and cache efficiency, **cap departure + journey arrival within 7 days (168 hours)** from now (`HTTP 400` if in the past >1h or >168h ahead). If any checkpoint's ETA exceeds available hourly slots, mark that checkpoint's weather as `unavailable`—never fabricate.
6. **Very Long Journeys:** E.g., Point Pedro to Dondra Head (~450–500 km, ~9–11 hours). Adaptive checkpoint spacing caps total checkpoints at **≤ 15**, keeping Open-Meteo requests bounded.
7. **Road Closures & Live Traffic:** ORS Directions V2 does **not** model real-time Sri Lankan traffic congestion or sudden road closures; documented prominently as a limitation.

---

## 4. Route Checkpoint & Arrival-Time Algorithm

### Why Constant Speed Is Not Assumed
Assuming a single average speed (e.g., 50 km/h) across an entire Sri Lankan trip distorts arrival times: urban exits (Colombo), expressways (E01/E04), and winding hill-country roads (Kandy–Nuwara Eliya) have vastly different speeds.

### Step-by-Step Algorithm (`CheckpointGenerator`)
1. **Extract Road Geometry & Step Durations:** Parse ORS GeoJSON `LineString` vertices $P_0 \dots P_M$ and `segments[].steps[]` (`distance_m`, `duration_s`, `way_points: [i_start, i_end]`).
2. **Distribute Travel Time Using Step Durations:**
   - For each step $[i_{\text{start}}, i_{\text{end}}]$, compute haversine sub-segment lengths $d_k$ along vertices $P_k \dots P_{k+1}$.
   - Assign cumulative elapsed time at each vertex $P_k$ proportionally within its step using the step's own `duration_s` (not a global average speed).
   - *Limitation:* ORS step durations reflect static OSM road-class/speed-limit heuristics, not live traffic.
3. **Sample Checkpoints Along Road Geometry:**
   - Always include **Origin** ($P_0$), any user-specified **intermediate stops**, and **Destination** ($P_M$).
   - Choose target distance interval $\Delta d$:
     - Total distance $\le 40\text{ km}$: $\Delta d = 10\text{ km}$
     - $40\text{–}150\text{ km}$: $\Delta d = 20\text{ km}$
     - $> 150\text{ km}$: $\Delta d = \max(25\text{ km}, D_{\text{total}} / 12)$ (caps intermediate checkpoints so total checkpoints $\le 15$).
   - Walk vertices $P_0 \dots P_M$; emit a checkpoint when distance since last checkpoint $\ge \Delta d$ **or** elapsed time since last checkpoint $\ge 30\text{ min}$ (interpolating `(lat, lon, distance_km, elapsed_s)` along the exact road edge $(P_{k-1}, P_k)$).
   - Deduplicate checkpoints within `< 2 km` of an adjacent stop/destination.
4. **Compute Arrival & Forecast Slot (`Asia/Colombo`):**
   - `eta_timestamp = departure_dt + timedelta(seconds=elapsed_s)` in `COLOMBO_TZ`.
   - Snap `eta_timestamp` to the nearest hourly NWP slot (`minute >= 30` → ceiling hour, else floor hour) as `forecast_hour_matched`. Do **not** linearly interpolate rainfall between hours.

---

## 5. Weather Retrieval Strategy

- Reuse `OpenMeteoExplorerClient.fetch_multi_point_forecasts(coords, forecast_hours=needed_horizon)`.
- With `≤ 15` checkpoints snapped to the `0.05°` cache grid (~5.5 km), a typical Colombo–Kandy trip (~115 km, ~7–8 checkpoints) requires **1 batched HTTP GET** (or `0` if cached), well below Open-Meteo's `1,000`-location server limit and `~8 KB` URL limit.
- For each checkpoint, look up the hourly record matching `forecast_hour_matched` (`Asia/Colombo`).
- **Safeguards:** Preserve `null` values, never assign current weather to future checkpoints, never assign the same timestamp to all checkpoints, and label every checkpoint `data_tier: "remote_estimate"`, `data_label: "model_estimated_forecast"`.

---

## 6. Journey Weather Report Design

1. **Journey Overview:** Origin, destination, stops, `departure_time`, `estimated_arrival_time`, `total_distance_km`, `estimated_duration_minutes`, `routing_provider`, `retrieval_timestamp`.
2. **Checkpoint Timeline:** Ordered list with `checkpoint_index`, `label` (Origin / Checkpoint N / Stop / Destination), `latitude`, `longitude`, `distance_from_origin_km`, `estimated_travel_time_minutes`, `eta_timestamp`, `forecast_hour_matched`, `temperature_c`, `apparent_temperature_c`, `rain_mm`, `precipitation_mm`, `precipitation_probability_pct`, `wind_speed_kmh`, `wind_direction_deg`, `wind_gusts_kmh`, `visibility_m`, `weather_condition`, and `availability` (`available` / `unavailable` / `stale`).
3. **Journey Map:** GeoJSON `LineString` road route, origin/destination/stop pins, and clickable checkpoint markers color-coded by forecast rain/condition.
4. **Journey Summary (Descriptive Only):** Max forecast hourly rainfall, temperature min/max, max wind gusts, min visibility, count of checkpoints with rain $> 0\text{ mm}$ or unavailable periods, and explicit limitations. **No** invented danger scores or safety guarantees.
5. **Official Advisories (Separate Section):** Active Dept. of Meteorology (`was.meteo.gov.lk`) warnings (or `"unavailable"` if `METEO_WAS_API_KEY` is unconfigured/failing), kept strictly separate from Open-Meteo forecasts.

---

## 7. Proposed Backend Architecture

- **New Modules:**
  - `backend/src/data/routing_client.py` (`RoutingProvider` ABC + `OpenRouteServiceClient` using `httpx.AsyncClient`, `8.0s` timeout, 1 transient timeout retry, 6-hour `BoundedTTLCache(max_entries=200)`).
  - `backend/src/services/checkpoint_generator.py` (`CheckpointGenerator` implementing the step-duration + adaptive sampling algorithm).
  - `backend/src/services/journey_weather_service.py` (`JourneyWeatherService` orchestrating boundary validation, routing, checkpointing, `OpenMeteoExplorerClient.fetch_multi_point_forecasts`, and separate `MeteoWASConnector` advisory lookup with 5-min cache).
  - `backend/src/api/v1/journey_routes.py` exposing:
    - `POST /api/v1/journey/route` (route geometry + distance/duration preview)
    - `POST /api/v1/journey/report` (complete route + checkpoints + weather + separate advisories)
- **Persistence:** `JourneyWeatherRepository` is **not** justified for MVP; ephemeral in-memory `BoundedTTLCache` avoids SQLite write contention and Render ephemeral-disk complexity.
- **Secrets:** `OPENROUTESERVICE_API_KEY` and `METEO_WAS_API_KEY` remain backend-only environment variables.

---

## 8. Proposed Frontend Architecture (`/journey-weather`)

- **Page:** `frontend/src/app/journey-weather/page.tsx` (added to `AppShell.tsx` navigation).
- **Components:**
  - Origin, destination, and optional stops search inputs (reusing `/api/v1/locations/search` with 400 ms debounce + ambiguity dropdown, plus "Pick on Map" toggle).
  - Departure date & time picker (`Asia/Colombo`, constrained to next 7 days).
  - `SriLankaJourneyMap.tsx` (Leaflet map with `isolate z-0`, route `GeoJSON` polyline, and checkpoint `CircleMarker`s with popups).
  - `JourneyTimeline.tsx` & `JourneySummaryCards.tsx` (matching Weather Explorer's dark theme, explicit `"Unavailable"` for `null`s, CC-BY 4.0 + ORS + OSM attributions, and separate Official Advisories card).

---

## 9. Cost & Resource Estimates (Zero-Cost Dev Target)

- **Per Journey Request:** `1` ORS routing call (`0` on 6h route cache hit) + `1` batched Open-Meteo call (`0` if all grid cells cached).
- **Checkpoints:** Typically `4–15` per Sri Lankan trip.
- **Expected Latency:** `~1.2–2.2 s` uncached (ORS ~500–900 ms + Open-Meteo batch ~700–1,000 ms); `~10–30 ms` when route and grid cells are cached.
- **Memory Impact:** `~1–2 MiB` for bounded route (200 entries) + forecast (500 entries) caches, keeping total container RAM well below Render Free Tier's `512 MiB` budget (baseline verified at `75.09 MiB`).
- **Quota Constraints:** ORS free tier (`2,000/day`, `40/min`) and Open-Meteo free tier (`10,000/day`, `600/min`) are sufficient for research/prototype traffic with caching, but commercial scaling requires paid plans.

---

## 10. Data Sufficiency, Limitations & Implementation Sequence

### Data Sufficiency
**Sufficient for a research/informational Journey Weather prototype.** All 13 weather variables, Sri Lanka Admin-0 boundaries, geocoding, and ORS Sri Lanka road routing are available without fabricating data.

### Key Limitations
1. Driving durations do **not** reflect live Sri Lankan traffic, roadworks, or weather-induced slowdowns.
2. Open-Meteo forecasts (~9–11 km grid) cannot resolve hyper-local microclimates or convective storm cells between checkpoints.
3. Weather may change between departure and arrival; arrival times are uncertain.
4. The system does **not** predict road safety, floodwater on roads, or passability.

### Recommended Implementation Sequence
1. **Phase 1 (Backend Routing & Checkpointing):** `RoutingClient` (ORS V2), `CheckpointGenerator`, and unit tests with mocked ORS responses.
2. **Phase 2 (Backend Journey Service & API):** `JourneyWeatherService`, Pydantic schemas, `POST /api/v1/journey/route` & `/report`, and FastAPI contract tests.
3. **Phase 3 (Frontend `/journey-weather`):** `SriLankaJourneyMap`, planner form, timeline/report UI, `typecheck`, `lint`, `build`, and browser E2E verification.
