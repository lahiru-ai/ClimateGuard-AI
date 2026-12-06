# ClimateGuard AI — Complete API Inventory

**Generated:** 2026-12-06 (`Asia/Colombo`, `+05:30`)  
**Application Entrypoint:** [`backend/src/api/main.py`](../../backend/src/api/main.py) (`app.version = 0.7.0-prototype`)  
**Total Application Operations Discovered:** **`44`** across **`43`** OpenAPI paths (`6` routers) + `4` built-in OpenAPI doc routes (`/docs`, `/redoc`, `/openapi.json`, `/docs/oauth2-redirect` disabled when `CG_ENV=production`).

---

## 1. Core Assessments, Health & System Metadata (`backend/src/api/v1/routes.py`)

| Method | Path | Request / Query / Path Inputs | Auth | Audited Status |
|---|---|---|---|---|
| `GET` | `/api/v1/health` | None | Public | **PASS** |
| `GET` | `/api/v1/info` | None | Public | **PASS** |
| `GET` | `/api/v1/data/availability` | None | Public | **PASS** |
| `POST` | `/api/v1/assessments/flood` | `FloodAssessmentRequest` | Public | **PASS** *(fixed LK bounds check)* |
| `POST` | `/api/v1/assessments/landslide` | `LandslideAssessmentRequest` | Public | **PASS** *(fixed LK bounds check)* |
| `POST` | `/api/v1/assessments/combined` | `CombinedAssessmentRequest` | Public | **PASS** *(fixed LK bounds check)* |
| `POST` | `/api/v1/assessments/flood/automatic` | `AutomaticAssessmentRequest` (`station_id`, `district`) | Public | **PASS** |
| `POST` | `/api/v1/assessments/landslide/automatic` | `AutomaticAssessmentRequest` | Public | **PASS** |
| `POST` | `/api/v1/assessments/combined/automatic` | `AutomaticAssessmentRequest` | Public | **PASS** |
| `POST` | `/api/v1/assessments/risk-map/point` | `RiskMapPointRequest` (`live_weather` / `synthetic_test`) | Public | **PASS** *(live & synthetic)* |

## 2. GIS & Geographic Coverage (`backend/src/api/v1/routes.py`)

| Method | Path | Parameters | Auth | Audited Status |
|---|---|---|---|---|
| `GET` | `/api/v1/gis/study-area` | None | Public | **PASS** |
| `GET` | `/api/v1/gis/terrain` | None | Public | **PASS** |
| `GET` | `/api/v1/gis/terrain/{station_id}` | `station_id` (path) | Public | **PASS** *(404 on unknown/traversal)* |
| `GET` | `/api/v1/gis/rivers` | None | Public | **PASS** |
| `GET` | `/api/v1/gis/watershed` | None | Public | **PASS** |
| `GET` | `/api/v1/gis/coverage-registry` | None | Public | **PASS** |
| `GET` | `/api/v1/gis/national-boundary` | None | Public | **PASS** |
| `GET` | `/api/v1/gis/districts` | `district` (optional query) | Public | **PASS** *(25 districts, 404 bad query)* |
| `GET` | `/api/v1/gis/basins` | `basin_id` (optional query) | Public | **PASS** *(404 bad query)* |

## 3. Official Warnings (`backend/src/api/v1/routes.py`)

| Method | Path | Parameters | Auth | Audited Status |
|---|---|---|---|---|
| `GET` | `/api/v1/warnings/summary` | None | Public | **PASS** |
| `GET` | `/api/v1/warnings/sources` | None | Public | **PASS** |
| `GET` | `/api/v1/warnings` | `hazard_type`, `issuing_authority`, `district`, `river_basin`, `status`, `issue_date` (query) | Public | **PASS** |
| `GET` | `/api/v1/warnings/{warning_id}` | `warning_id` (path) | Public | **PASS** *(404 on nonexistent)* |

## 4. Stored Station Weather & Admin Trigger (`backend/src/api/v1/weather_routes.py`)

| Method | Path | Parameters | Auth | Audited Status |
|---|---|---|---|---|
| `GET` | `/api/v1/weather/summary` | None | Public | **PASS** |
| `GET` | `/api/v1/weather/stations` | None | Public | **PASS** |
| `GET` | `/api/v1/weather/stations/{station_id}` | `station_id` (path) | Public | **PASS** *(404 on unknown)* |
| `GET` | `/api/v1/weather/history/{station_id}` | `station_id` (path), `limit` (`1–240`) | Public | **PASS** |
| `GET` | `/api/v1/weather/forecast/{station_id}` | `station_id` (path), `limit` (`1–96`) | Public | **PASS** |
| `GET` | `/api/v1/weather/status` | None | Public | **PASS** |
| `POST` | `/api/v1/weather/collect` | `X-Admin-Key` (header) | Admin key (`403`/`503`) | **PASS** *(auth rejection verified; live batch write tested in unit tests)* |

## 5. Sri Lanka Weather Explorer & Geocoding (`backend/src/api/v1/weather_explorer_routes.py`)

| Method | Path | Parameters | Auth | Audited Status |
|---|---|---|---|---|
| `GET` | `/api/v1/locations/search` | `q` (`1–100` chars), `limit` (`1–20`) | Public | **PASS** *(live Open-Meteo Geocoding)* |
| `GET` | `/api/v1/weather/explore` | `latitude`, `longitude`, `forecast_hours` (`1–72`) | Public | **PASS** *(live Open-Meteo + LK bounds)* |

## 6. Journey Routing & Weather (`backend/src/api/v1/journey_routes.py`)

| Method | Path | Parameters | Auth | Audited Status |
|---|---|---|---|---|
| `POST` | `/api/v1/journey/route` | `JourneyRouteRequest` | Public | **PASS** *(live OpenRouteService + mocked unit tests)* |
| `POST` | `/api/v1/journey/report` | `JourneyRouteRequest` | Public | **PASS** *(live ORS + Open-Meteo + fixed clock fixture)* |

## 7. Notifications & Preferences (`backend/src/api/v1/notifications_routes.py`)

| Method | Path | Parameters | Auth | Audited Status |
|---|---|---|---|---|
| `GET` | `/api/v1/notifications` | `unread_only`, `category`, `hazard_type` | `X-User-Id` (`401` dev / `403` prod) | **PASS** *(in-memory store)* |
| `GET` | `/api/v1/notifications/unread-count` | None | `X-User-Id` | **PASS** |
| `PATCH` | `/api/v1/notifications/{notification_id}/read` | `notification_id` (path) | `X-User-Id` | **PASS** *(404 missing ID)* |
| `GET` | `/api/v1/notification-preferences` | None | `X-User-Id` | **PASS** |
| `PUT` | `/api/v1/notification-preferences` | `NotificationPreferencesUpdate` | `X-User-Id` | **PASS** *(blocks external without opt-in)* |
| `POST` | `/api/v1/notification-subscriptions` | `SubscriptionCreateRequest` | `X-User-Id` | **PASS** *(returns `201`)* |
| `DELETE` | `/api/v1/notification-subscriptions/{subscription_id}` | `subscription_id` (path) | `X-User-Id` | **PASS** *(cross-user isolated `404`)* |

## 8. Multilingual AI Assistant (`backend/src/api/v1/assistant_routes.py`)

| Method | Path | Parameters | Auth | Audited Status |
|---|---|---|---|---|
| `GET` | `/api/v1/assistant/health` | None | Public | **PASS** *(reports Ollama offline honestly)* |
| `GET` | `/api/v1/assistant/suggestions` | None | Public | **PASS** |
| `POST` | `/api/v1/assistant/chat` | `AssistantChatRequest` (`message`, `preferred_language`, `conversation_id`) | Public | **PASS** *(FAQ fallback tested live; Ollama LLM unavailable)* |
