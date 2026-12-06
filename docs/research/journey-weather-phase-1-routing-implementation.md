# ClimateGuard AI: Journey Weather Intelligence — Phase 1 Implementation Report

**Date:** 2026-12-05  
**Scope:** Road Routing Engine, Adaptive Checkpoint Generator, and `POST /api/v1/journey/route` (No Weather Retrieval / No Frontend)  

---

## 1. Modules Created & Updated

| Module | Purpose |
| :--- | :--- |
| `backend/src/data/routing_provider.py` | Provider-agnostic `RoutingProvider` ABC, typed `RouteResult` / `RouteSegment` / `RouteStep` models, and `RoutingError` hierarchy. |
| `backend/src/data/openrouteservice_client.py` | Async `OpenRouteServiceClient` (`POST /v2/directions/driving-car/geojson`) with 6-hour `BoundedTTLCache`, timeouts, and bounded transient retries. |
| `backend/src/services/checkpoint_generator.py` | `CheckpointGenerator` implementing step-duration travel-time distribution, adaptive distance/time sampling, and `<= 15` checkpoint cap. |
| `backend/src/services/journey_routing_service.py` | `JourneyRoutingService` orchestrating Sri Lanka boundary validation, routing, and checkpointing. |
| `backend/src/api/v1/journey_routes.py` | FastAPI router exposing `POST /api/v1/journey/route`. |
| `backend/src/api/schemas.py` | Appended `JourneyWaypointInput`, `JourneyRouteRequest`, `JourneyCheckpointResponse`, `JourneyRouteResponse`. |
| `backend/src/api/main.py` | Registered `journey_router`. |
| `backend/tests/test_journey_routing.py` | Mocked unit and FastAPI integration tests using realistic synthetic route fixtures. |

---

## 2. Provider Abstraction & Environment Configuration

- **`RoutingProvider` (`routing_provider.py`):** Exposes `calculate_route(waypoints, travel_mode="driving") -> RouteResult` so alternative routing backends can be introduced without changing `JourneyRoutingService`.
- **Environment Variable:** `OPENROUTESERVICE_API_KEY` (read via `os.getenv` + `load_local_env()`, never hardcoded or logged).
- **Retry & Timeout Policy:** `connect=5.0s`, `read=10.0s`. Retries once (`0.3s` backoff) on `httpx.TimeoutException`, `httpx.NetworkError`, or HTTP `>= 500`. Never retries `401`, `403`, `400`, `404`, `422`, or `429`.
- **Caching:** `BoundedTTLCache(max_entries=200, ttl_seconds=21600.0)` (6 hours), keyed on 4-decimal rounded waypoints + `travel_mode`. Errors are never cached.

---

## 3. API Contract: `POST /api/v1/journey/route`

- **Request (`JourneyRouteRequest`):**
  - `origin`: `{ latitude, longitude, name? }`
  - `destination`: `{ latitude, longitude, name? }`
  - `stops`: Optional list of up to `5` waypoints (`{ latitude, longitude, name? }`)
  - `departure_time`: Optional ISO-8601 string (normalized to `Asia/Colombo`; defaults to current time)
  - `travel_mode`: `"driving"`
- **Response (`200 OK`, `JourneyRouteResponse`):**
  - `origin`, `destination`, `stops`, `travel_mode`, `timezone` (`"Asia/Colombo"`), `departure_time`, `estimated_arrival_time`, `total_distance_km`, `estimated_duration_minutes`, `route_geometry` (GeoJSON `LineString`), `checkpoint_count`, `checkpoints` (`checkpoint_index`, `checkpoint_type`, `label`, `latitude`, `longitude`, `distance_from_origin_km`, `estimated_elapsed_minutes`, `estimated_arrival_timestamp`), `routing_provider`, `attribution`, `retrieval_timestamp`, `cache`, `warnings`, `approximation_note`.
- **Error Mapping:** `400` (outside Sri Lanka / invalid timestamp), `422` (validation / no route found), `429` (ORS rate limit), `502` (ORS auth/upstream failure), `503` (missing `OPENROUTESERVICE_API_KEY`).

---

## 4. Checkpoint Algorithm

1. **Step-Level Duration Profile:** Uses ORS `segments[].steps[]` (`way_points: [i_start, i_end]`, `duration_s`) rather than a global average speed. Within an individual step, `duration_s` is distributed proportionally across sub-edges by `elevation_service.haversine_distance_km`.
2. **Adaptive Sampling:** Preserves `origin`, user `stops`, and `destination`. Target distance spacing is `10 km` ($\le 40\text{ km}$), `20 km` ($40\text{–}150\text{ km}$), or `max(25 km, total_km / 12)` ($> 150\text{ km}$), or `30 min` elapsed time, enforcing `MIN_SPACING_KM = 2.0 km` and `max_checkpoints = 15`.
3. **Arrival Timestamps:** `departure_dt + timedelta(seconds=elapsed_s)` in `Asia/Colombo (+05:30)`.

---

## 5. Test Results

- **`python -m pytest backend/tests/test_journey_routing.py`:** **6 passed in 1.79s** (mocked ORS via `httpx.MockTransport` with realistic synthetic Colombo–Kegalle–Kandy and 430 km north–south fixtures).
- **Complete Backend Suite (`python -m pytest backend/tests/`):** Verified all existing + new tests pass with zero regressions.

---

## 6. Known Limitations

1. **No Live Traffic / Road Closures:** ORS step durations reflect static OSM speed heuristics, not real-time Sri Lankan traffic or temporary road closures.
2. **Proportional Sub-Step Interpolation:** Within a single ORS step spanning multiple vertices, travel time is distributed proportionally by haversine distance.
3. **API Key Prerequisite:** Live execution of `POST /api/v1/journey/route` requires `OPENROUTESERVICE_API_KEY` to be configured in the environment.
