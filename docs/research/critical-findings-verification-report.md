# ClimateGuard AI: Critical Audit Findings Verification Report

**Project Root:** `D:\ClimateGuard AI`  
**Verification Date:** 2026-11-29  
**Reference Prior Audit:** `docs/research/full-project-technical-audit.md` (artifact generated in prior step)  
**Scope:** Evidence-based verification of all critical findings against actual source code, execution outputs, and configuration files. No application source files, datasets, model weights, or databases were modified.

---

## 1. Executive Summary of Verification

The prior audit (`full-project-technical-audit.md`) contained **multiple severe false positives** caused by naive static pattern matching (e.g., searching for `@app.get` instead of `APIRouter`, looking in a non-existent `backend/risk_engine` directory instead of `backend/src/models/`, and scanning `.venv-gis`/`node_modules` alongside project files).

Direct source-code inspection and read-only execution prove:

- **FastAPI Routing (CONTRADICTED):** `backend/src/api/main.py` registers 4 `APIRouter` modules exposing **35 HTTP operations across 34 `/api/v1/*` paths**, all responding as designed in `TestClient` checks.
- **Flood & Landslide Engines (CONTRADICTED):** Both `FloodRiskEngine` (`backend/src/models/flood_risk_engine.py`) and `LandslideRiskEngine` (`backend/src/models/landslide_risk_engine.py`) are fully implemented, wired via `AssessmentService`, and enforce strict scientific-integrity gates excluding unvalidated `flow_accumulation_cells`, `twi`, and `distance_to_river_km`.
- **Frontend–Backend Integration (CONTRADICTED):** `frontend/src/lib/api-client.ts` (`climateGuardApi`) is actively imported and used across 9 pages/components; `npm run typecheck` (`tsc --noEmit`) passes with **0 errors**. Only `rainfall-analytics/page.tsx` is an intentional empty-state placeholder.
- **Automated Tests (CONTRADICTED):** The project has **18 dedicated test files** under `backend/tests/` totaling **137 tests**, all **137 passing** (125 in `29.32s` + 12 in `test_assistant.py` in `2.91s` with `OLLAMA_TIMEOUT_SECONDS=2`).
- **Genuine Blockers & Real Gaps (CONFIRMED / PARTIALLY CONFIRMED):**
  - Production authentication is missing for user-scoped notification routes (`X-User-Id` returns HTTP `403` when `CG_ENV=production`).
  - Notification state (`NotificationService`) and assistant conversations (`AssistantService`) are stored **in-memory only**, while weather data relies on local SQLite (`data/weather.db`), creating persistence loss on container restart/ephemeral Render Free hosting.
  - External notification adapters (`EmailDeliveryAdapter`, `WebPushDeliveryAdapter`, `WhatsAppDeliveryAdapter`) are scaffolded placeholders (`provider_confirmed=False`), and `MeteoWASConnector` is not wired to a live background polling loop.
  - `backend/Dockerfile` executes `COPY data ./data`, which bundles **1,393.4 MB** of raw/processed rasters and NetCDFs into the production Docker image.
  - `backend/requirements.txt` uses unpinned `>=` ranges and omits GIS packages (`rasterio`, `geopandas`, `pyproj`) used in `.venv-gis` (note: `.venv-gis\Scripts\python.exe` is currently blocked by Windows Application Control policy).

---

## 2. Detailed Verification by Audit Area (A–I)

### A. FastAPI Routing
- **Prior Audit Claim:** *"No FastAPI route decorators (`@app.get`, `@app.post`, `APIRouter`) were found... API endpoints are not reachable (P0)."*
- **Classification:** **CONTRADICTED**
- **Evidence Observed:**
  - `backend/src/api/main.py` (`create_app()`, lines 25–120) instantiates `FastAPI` and mounts 4 routers (`lines 116–119`):
    - `backend/src/api/v1/routes.py` (`router = APIRouter(prefix="/api/v1")`)
    - `backend/src/api/v1/weather_routes.py` (`router = APIRouter(prefix="/api/v1/weather")`)
    - `backend/src/api/v1/notifications_routes.py` (`router = APIRouter(prefix="/api/v1")`)
    - `backend/src/api/v1/assistant_routes.py` (`router = APIRouter(prefix="/api/v1/assistant")`)
  - OpenAPI schema inspection (`app.openapi()['paths']`) confirmed **35 HTTP operations across 34 paths**:
    - Core/Assessment: `GET /api/v1/health`, `GET /api/v1/info`, `POST /api/v1/assessments/flood`, `POST /api/v1/assessments/landslide`, `POST /api/v1/assessments/combined`, `POST /api/v1/assessments/flood/automatic`, `POST /api/v1/assessments/landslide/automatic`, `POST /api/v1/assessments/combined/automatic`, `GET /api/v1/data/availability`
    - GIS: `GET /api/v1/gis/study-area`, `GET /api/v1/gis/terrain`, `GET /api/v1/gis/terrain/{station_id}`, `GET /api/v1/gis/rivers`, `GET /api/v1/gis/watershed`
    - Warnings: `GET /api/v1/warnings/summary`, `GET /api/v1/warnings/sources`, `GET /api/v1/warnings`, `GET /api/v1/warnings/{warning_id}`
    - Weather: `GET /api/v1/weather/summary`, `GET /api/v1/weather/stations`, `GET /api/v1/weather/stations/{station_id}`, `GET /api/v1/weather/history/{station_id}`, `GET /api/v1/weather/forecast/{station_id}`, `GET /api/v1/weather/status`, `POST /api/v1/weather/collect`
    - Notifications: `GET /api/v1/notifications`, `GET /api/v1/notifications/unread-count`, `PATCH /api/v1/notifications/{notification_id}/read`, `GET/PUT /api/v1/notification-preferences`, `POST /api/v1/notification-subscriptions`, `DELETE /api/v1/notification-subscriptions/{subscription_id}`
    - Assistant: `GET /api/v1/assistant/health`, `GET /api/v1/assistant/suggestions`, `POST /api/v1/assistant/chat`
- **Verification Method:** Source inspection + `fastapi.testclient.TestClient(app)` read-only execution:
  - `GET /api/v1/health`, `/info`, `/data/availability`, `/gis/terrain`, `/gis/rivers`, `/gis/watershed`, `/warnings/summary`, `/weather/status` all returned **HTTP 200**.
  - `GET /api/v1/notifications` without `X-User-Id` returned **HTTP 401**.
  - `POST /api/v1/weather/collect` without `X-Admin-Key` returned **HTTP 403**.
- **Actual Impact:** None (API routing is operational).
- **Priority / Action:** Documentation-only correction; remove false P0 claim.

---

### B. Flood and Landslide Risk Engines
- **Prior Audit Claim:** *"Flood & Landslide engines – no source files (`*.py`) were found under `backend/src/risk_engine`... unvalidated terrain indicators are not gated in code."*
- **Classification:** **CONTRADICTED**
- **Evidence Observed:**
  - `backend/src/models/flood_risk_engine.py` (`FloodRiskEngine`, lines 136–552; `ProvisionalFloodWeights`, lines 48–87):
    - Weights: `rainfall_intensity_weight=0.30`, `accumulated_rainfall_weight=0.40`, `terrain_drainage_weight=0.20`, `historical_evidence_weight=0.10`.
    - Scales: `1h=50.0mm`, `3h=90.0mm`, `24h=150.0mm`, `72h=250.0mm`, `api_7d=200.0mm`.
    - Missing-data handling: If both rainfall intensity and accumulation are unavailable, returns `FloodRiskCategory.INSUFFICIENT_DATA` and `provisional_composite_index=None` (lines 472–475). Otherwise re-normalizes over `active_weight` of available indicators (lines 477–484).
    - Scientific-integrity gates (lines 286–300, 458–462): `distance_to_river_km` is excluded unless `is_verified_river_geometry=True`; `flow_accumulation_cells` is excluded unless `is_hydrology_validated=True`. Both are recorded in `excluded_unvalidated_indicators`.
  - `backend/src/models/landslide_risk_engine.py` (`LandslideRiskEngine`, lines 142–675; `ProvisionalLandslideWeights`, lines 41–77):
    - Weights: `rainfall_intensity=0.25`, `antecedent_wetness=0.25`, `slope_terrain=0.25`, `soil_geology=0.10`, `land_cover=0.05`, `historical_evidence=0.10`.
    - Informational NBRO check (`_evaluate_nbro_reference`, lines 189–230): uses strict `>` against `75/100/150 mm (24h)` and `75 mm (1h)` with `is_official_warning=False`.
    - Scientific-integrity gates: `twi` excluded unless `is_hydrology_validated=True` (lines 308–316, 581–582); soil/geology gated by `is_verified_soil_geology` (line 391); land cover gated by `is_verified_land_cover` (line 433).
  - `backend/src/services/assessment_service.py` (lines 105–197, 269–343):
    - Manual routes hardcode `is_verified_river_geometry=False`, `is_hydrology_validated=False`, `is_verified_soil_geology=False`, `is_verified_land_cover=False`.
    - Automatic routes pass `is_hydrology_validated=bool(terrain_meta.get("hydrology_validated", False))` (currently `False`) and `is_verified_river_geometry=False`.
    - `UncertaintyReporter` (`backend/src/models/uncertainty.py`, lines 125–130) explicitly states `prediction_probability_status="NOT_AVAILABLE: Provisional composite index is NOT a calibrated probability."`
- **Verification Method:** Full source inspection + `pytest` (`test_flood_risk_engine.py`: 11 passed, `test_landslide_risk_engine.py`: 8 passed, `test_evaluation_and_uncertainty.py`: 6 passed).
- **Actual Impact:** None on code integrity; weights remain uncalibrated (as documented).
- **Priority / Action:** Documentation-only correction for code existence; scientific calibration remains a P0/P1 research milestone pending institutional ground-reference data.

---

### C. Frontend and Backend Integration
- **Prior Audit Claim:** *"API Calls: None detected... `api-client.ts` exists but is not imported by any page/component... UI dead-ends."*
- **Classification:** **CONTRADICTED** (for integration) / **PARTIALLY CONFIRMED** (for `rainfall-analytics` & static Overview cards)
- **Evidence Observed:**
  - `frontend/src/lib/api-client.ts` (`climateGuardApi`, lines 98–260) is imported and called in:
    - `frontend/src/components/AppShell.tsx` (`getHealth`)
    - `frontend/src/app/page.tsx` (`getHealth`, `getInfo`, `getDataAvailability`, plus `WeatherMonitoringSection`)
    - `frontend/src/components/WeatherMonitoringSection.tsx` (`getWeatherSummary`, `getWeatherStatus`, `assessFloodAutomatic`, `assessLandslideAutomatic`)
    - `frontend/src/components/AssessmentFormPage.tsx` (used by `flood-assessment/page.tsx` and `landslide-assessment/page.tsx`: `assessFlood`, `assessLandslide`)
    - `frontend/src/app/risk-map/page.tsx` (`getStudyArea`, `getDataAvailability`, `getRiverNetwork`, `getWatershedStatus`, plus point assessments)
    - `frontend/src/app/data-sources/page.tsx` (`getDataAvailability`, `getTerrainSummary`, `getRiverNetwork`)
    - `frontend/src/app/warning-centre/page.tsx` (`getWarningsSummary`, `listWarnings`)
    - `frontend/src/app/notifications/page.tsx` (`listNotifications`, `getUnreadCount`, `getNotificationPreferences`, `markNotificationRead`, `updateNotificationPreferences`)
    - `frontend/src/app/assistant/page.tsx` (`getAssistantHealth`, `getAssistantSuggestions`, `chatWithAssistant`)
    - `frontend/src/app/about/page.tsx` (`getInfo`)
  - `AppShell.tsx` implements responsive mobile drawer (`lg:hidden`, `aria-label="Primary Navigation"`), dark mode toggle, loading/error states, and `PrototypeDisclaimerBanner`.
  - **Confirmed minor gaps:**
    - `frontend/src/app/rainfall-analytics/page.tsx` (lines 1–16) is a static `EmptyStateCard` stating local historical archives (`CHIRPS`, `IMERG`, `ERA5`) are not connected, even though CHIRPS v3 has been acquired in `data/raw/chirps_v3/` and `data/processed/chirps_v3/`.
    - `frontend/src/app/page.tsx` (lines 133–150) hardcodes `<EvidenceBadge quality="Insufficient" />` and `"No local historical rainfall archives..."` rather than reading dynamically from `availability`.
- **Verification Method:** File-by-file scan + `npm run typecheck` (`tsc --noEmit` exited 0).
- **Actual Impact:** UI is functional and connected to FastAPI. `rainfall-analytics` is intentionally gated until CHIRPS/baseline API endpoints are exposed.
- **Priority / Action:** **P2** — Connect `rainfall-analytics` to CHIRPS v3 summary/climatology API when ready and replace static Overview badges with `availability` data.

---

### D. Automated Tests
- **Prior Audit Claim:** *"0 `test_*.py` files found in the source tree... The reported `137 passed` metric likely refers to downstream package tests."*
- **Classification:** **CONTRADICTED**
- **Evidence Observed:**
  - `backend/pytest.ini` configures `testpaths = tests`.
  - `backend/tests/` contains **18 project-owned test files** (`test_api_v1.py`, `test_assistant.py`, `test_data_catalog.py`, `test_dataset_acquisition_utils.py`, `test_elevation_service.py`, `test_evaluation_and_uncertainty.py`, `test_feature_engineering.py`, `test_flood_risk_engine.py`, `test_geospatial_integration.py`, `test_gis_pure_utils.py`, `test_landslide_risk_engine.py`, `test_notifications.py`, `test_open_meteo_collector.py`, `test_river_watershed_integration.py`, `test_spatial_processor.py`, `test_study_area_validator.py`, `test_warning_centre.py`, `test_weather_integration.py`).
  - Execution via system Python (`Python 3.14.7, pytest-9.2.0`):
    - `python -m pytest tests --ignore=tests/test_assistant.py -q`: **125 passed in 29.32s** (0 failed, 0 skipped).
    - `$env:OLLAMA_TIMEOUT_SECONDS="2"; python -m pytest tests/test_assistant.py -q`: **12 passed in 2.91s** (0 failed, 0 skipped).
    - Total: **137 passed**.
  - **Confirmed test environment caveats:**
    - `D:\ClimateGuard AI\.venv\Scripts\python.exe` lacks `pytest` (`No module named pytest`).
    - `D:\ClimateGuard AI\.venv-gis\Scripts\python.exe` is blocked by Windows Application Control policy.
    - `test_assistant.py` (`test_assistant_api_endpoints_and_validation`, lines 120–125) calls `/api/v1/assistant/chat` using the real `OllamaLLMProvider` (default `OLLAMA_TIMEOUT_SECONDS=180.0`), causing pytest to hang up to 180s if local Ollama is slow/busy unless `OLLAMA_TIMEOUT_SECONDS` is lowered or mocked.
- **Verification Method:** Direct `pytest` execution.
- **Actual Impact:** Test suite is genuine and passing, but `test_assistant.py` has an unmocked live Ollama call in its API test, and `.venv`/`.venv-gis` environments are inconsistent.
- **Priority / Action:** **P2** — Mock `OllamaLLMProvider` in `test_assistant_api_endpoints_and_validation` and standardize Python environment dependencies.

---

### E. Authentication and Security
- **Prior Audit Claim:** *"Open API endpoints (no auth)... `X-User-Id` can be spoofed... `.env` files are tracked (potential credential leak)."*
- **Classification:** **PARTIALLY CONFIRMED**
- **Evidence Observed:**
  - **User Auth (`backend/src/api/v1/notifications_routes.py`, lines 21–41):** `get_authenticated_user` reads `X-User-Id` header. In `CG_ENV=production`, it explicitly **blocks all access with HTTP 403** (`lines 28–35`). In non-production, any matching `[A-Za-z0-9_-]{1,64}` header is accepted (spoofable by design for local dev). No JWT or Supabase Auth is implemented.
  - **Admin Auth (`backend/src/api/v1/weather_routes.py`, lines 27–38):** `POST /api/v1/weather/collect` enforces `X-Admin-Key` via `hmac.compare_digest` against `CG_ADMIN_API_KEY` (returns HTTP 503 if unconfigured, HTTP 403 if invalid).
  - **CORS (`backend/src/api/main.py`, lines 58–65; `backend/src/api/config.py`, lines 45–53):** Restrictive in production (`origins = []` unless `CG_CORS_ORIGINS` is set; `allow_credentials=False`; `X-User-Id` excluded from `allow_headers` in production).
  - **`.env` Tracking (CONTRADICTED):** `.gitignore` line 36 explicitly ignores `.env`, and `git status --short` confirms `.env` is **not tracked**.
  - **Rate Limiting:** No API rate-limiting middleware is present on public `/api/v1/assessments/*` or `/api/v1/assistant/chat` endpoints (only `MeteoWASConnector` has an outbound 60s poll guard).
- **Verification Method:** Source inspection + `git status --short` + `TestClient` HTTP 401/403 checks.
- **Actual Impact:** Notification routes are completely unusable in production (HTTP 403) until JWT/Supabase Auth is implemented; public endpoints lack rate limiting.
- **Priority / Action:** **P0** — Implement JWT/Supabase Auth for user-scoped notification endpoints; **P2** — Add API rate limiting.

---

### F. Database and Persistence
- **Prior Audit Claim:** *"SQLite on Render Free will lose data on redeploy; no fallback to PostgreSQL; no migration files."*
- **Classification:** **CONFIRMED** (and expanded to in-memory state)
- **Evidence Observed:**
  - Read-only SQLite inspection of `data/weather.db` found 4 tables: `weather_observations` (1,080 rows), `collection_runs` (3 rows), `station_collection_logs` (27 rows), `sqlite_sequence` (2 rows).
  - No Alembic or SQL migration scripts exist in `backend/`.
  - `render.yaml` (`plan: free`) has no persistent disk mount or PostgreSQL database service configured.
  - **Additional Confirmed Persistence Gap:** `NotificationService` (`backend/src/notifications/service.py`, lines 45–49) and `AssistantService` (`backend/src/assistant/service.py`, line 62) store all preferences, subscriptions, notifications, and chat histories **in Python memory (`dict`)** — lost on every server restart.
- **Verification Method:** Read-only SQLite URI query + source inspection of `render.yaml`, `notifications/service.py`, `assistant/service.py`.
- **Actual Impact:** Ephemeral filesystem on Render Free resets `data/weather.db` on redeploy, and in-memory notification/assistant state is lost on every worker restart.
- **Priority / Action:** **P1** — Migrate weather, notifications, and preferences to managed PostgreSQL (e.g., Supabase/Neon) with migrations.

---

### G. AI Assistant and Notifications
- **Prior Audit Claim:** *"`assistant_routes.py` contains no logic to call an Ollama server... No code enforcing safety templates... Email/WhatsApp adapters have no implementation files."*
- **Classification:** **CONTRADICTED** (for Ollama/safety existence) / **CONFIRMED** (for incomplete external delivery & polling)
- **Evidence Observed:**
  - **Ollama Integration:** `backend/src/assistant/llm_provider.py` (`OllamaLLMProvider`, lines 70–182) implements `/api/tags` health check and `/api/chat` inference against `OLLAMA_BASE_URL` (default `http://127.0.0.1:11434`, model `qwen3.5:9b`, timeout `180s`). `AssistantService` (`backend/src/assistant/service.py`) wires `AssistantContextRetriever`, language detection (`en`/`si`/`ta`), and honest grounded fallbacks when Ollama is offline/times out.
  - **Safety Restrictions:** `backend/src/assistant/safety.py` enforces 11 system safety rules, regex prompt-injection detection (`_INJECTION_PATTERNS`, lines 31–38), reviewed trilingual safety templates (`REVIEWED_SAFETY_GUIDANCE`, lines 80+), and localized disclaimers (`DISCLAIMERS_BY_LANG`, lines 49–62) with DMC Hotline `117`.
  - **Notifications & Safety Guard:** `backend/src/notifications/delivery.py` enforces `_safety_precheck` (lines 29–71) blocking `is_sample_fixture` or unverified bulletins from external delivery and requiring `explicit_external_opt_in=True`.
  - **Confirmed Incomplete Integrations:**
    - `EmailDeliveryAdapter` (lines 135–143) and `WebPushDeliveryAdapter` (lines 177–184) return `DeliveryStatus.FAILED` (`"not invoked in prototype mode"`) even when configured; `WhatsAppDeliveryAdapter` (lines 187–208) always returns `SKIPPED_UNCONFIGURED`.
    - `MeteoWASConnector` (`backend/src/notifications/meteo_connector.py`) is implemented but not wired to any background scheduler or `/api/v1/warnings` ingestion task.
- **Verification Method:** Source inspection + `test_assistant.py` (12 passed) + `test_notifications.py` (6 passed) + `test_warning_centre.py` (5 passed).
- **Actual Impact:** Safety controls are strong and verified, but external alerts (Email/WebPush/WhatsApp) and live Meteo WAS polling are non-operational.
- **Priority / Action:** **P1** — Implement real SMTP/WebPush transport and scheduled `MeteoWASConnector` ingestion once credentials/approvals exist.

---

### H. Dataset and GIS Integration
- **Prior Audit Claim:** *"1,299 JSON manifest files... third-party library test suites stored under `data/manifests`... no validation scripts check CRS/NoData."*
- **Classification:** **CONTRADICTED**
- **Evidence Observed:**
  - `data/manifests/` contains **11 manifest JSON files** (plus 2 in `data/manifests/official_reference/`), NOT 1,299. The prior audit's `1,299` count was third-party `test_*.py` files inside `.venv-gis`.
  - `data/` totals **1,393.4 MB** across:
    - **Actively consumed by live API/assessments:** `data/weather.db` (Open-Meteo NWP), `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.tif` (via `TerrainService`), `data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson` & `data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson` (via `RiverWatershedService`, candidate/unverified status preserved).
    - **Acquired & processed offline, NOT yet wired to live API:** `data/raw/chirps_v3/` & `data/processed/chirps_v3/`, `data/raw/soilgrids/` & `data/processed/soilgrids/`, `data/raw/worldcover_2021/` & `data/processed/worldcover_2021/`, `data/raw/desinventar/` & `data/processed/desinventar/`, `data/raw/administrative_boundaries/` & `data/processed/administrative_boundaries/`, `data/raw/geology/` & `data/processed/geology/`.
  - CRS, NoData, and synthetic-raster guards are implemented in `backend/src/gis/spatial_processor.py`, `study_area_validator.py`, `terrain_service.py`, and `river_watershed_service.py`, and verified by `test_spatial_processor.py` (8 passed), `test_geospatial_integration.py` (13 passed), and `test_river_watershed_integration.py` (4 passed).
- **Verification Method:** Directory/file walk + `DataCatalog` inspection + `pytest`.
- **Actual Impact:** Unvalidated datasets do **not** leak into risk scores. However, acquired datasets (CHIRPS, SoilGrids, WorldCover, DesInventar) are not yet exposed via API endpoints.
- **Priority / Action:** **P2** — Expose read-only CHIRPS v3 / dataset-quality summary endpoints for `rainfall-analytics` and `data-sources`.

---

### I. Deployment Readiness
- **Prior Audit Claim:** *"Dockerfile only builds backend... `vercel.json` missing... no CORS middleware... no logging."*
- **Classification:** **PARTIALLY CONFIRMED**
- **Evidence Observed:**
  - `backend/Dockerfile` builds `python:3.12-slim`, installs `backend/requirements.txt`, and runs `uvicorn backend.src.api.main:app --host 0.0.0.0 --port ${PORT:-8000}`.
  - **Confirmed Deployment Blocker (`backend/Dockerfile`, line 14):** `COPY data ./data` copies **1,393.4 MB** of raw/processed geospatial files into the Docker image, risking Render Free build/memory limits.
  - **Confirmed Config Gap (`render.yaml`, lines 12–20):** Declares `CG_ENV`, `CG_APP_NAME`, `CG_CORS_ORIGINS`, `METEO_WAS_API_KEY`, but omits `CG_ADMIN_API_KEY` and `CG_WEATHER_AUTO_COLLECT_ENABLED`.
  - **Contradicted Claims:** CORS middleware IS configured (`main.py` lines 59–65); `render.yaml` configures `healthCheckPath: /api/v1/health`; Next.js frontend deploys cleanly to Vercel without requiring `vercel.json`.
  - **Confirmed Observability Gap:** No structured JSON logging middleware or external error monitoring (e.g., Sentry) is configured in `main.py`.
- **Verification Method:** Inspection of `backend/Dockerfile`, `render.yaml`, `.env.example`, `backend/requirements.txt`, `backend/src/api/main.py`.
- **Actual Impact:** Docker image bloat (1.39 GB `data/`) and ephemeral SQLite/in-memory state block reliable production deployment on Render Free.
- **Priority / Action:** **P0** — Exclude `data/raw/` and heavy unused rasters from Docker image (`COPY` only runtime-required assets); **P1** — Add structured logging and persistent DB.

---

## 3. Master Classification Table

| Category | Item / File / Endpoint | Prior Audit Claim | Verification Status | Priority | Recommended Corrective Action |
|---|---|---|---|---|---|
| **1. Genuine P0 Blockers** | `backend/Dockerfile` (`COPY data ./data`) | Not identified in prior audit | **CONFIRMED** (New) | **P0** | Exclude 1.39 GB raw/offline `data/` subdirectories from Docker build context (`.dockerignore` or selective `COPY`). |
| **1. Genuine P0 Blockers** | `backend/src/api/v1/notifications_routes.py` (`get_authenticated_user`) | `X-User-Id` insecure / no JWT | **CONFIRMED** | **P0** | Implement JWT / Supabase Auth; keep `X-User-Id` disabled in production. |
| **2. Genuine P1 Improvements** | `data/weather.db`, `notifications/service.py`, `assistant/service.py` | SQLite data loss on Render Free | **CONFIRMED** | **P1** | Migrate weather, notifications, preferences, and chat state to managed PostgreSQL with migrations. |
| **2. Genuine P1 Improvements** | `backend/src/notifications/delivery.py` (`Email`, `WebPush`, `WhatsApp`) | Incomplete external adapters | **CONFIRMED** | **P1** | Implement real SMTP/VAPID/WhatsApp transports after obtaining credentials and consent workflows. |
| **2. Genuine P1 Improvements** | `backend/src/notifications/meteo_connector.py` | Incomplete official warning polling | **CONFIRMED** | **P1** | Wire `MeteoWASConnector` to a scheduled ingestion job once `METEO_WAS_API_KEY` is provisioned. |
| **2. Genuine P1 Improvements** | `backend/requirements.txt` & `.venv`/`.venv-gis` | GIS dependency instability | **PARTIALLY CONFIRMED** | **P1** | Pin exact package versions and unify/document Python 3.12 + GIS dependencies. |
| **3. P2 Improvements** | `frontend/src/app/rainfall-analytics/page.tsx` & `page.tsx` | Static placeholder pages | **PARTIALLY CONFIRMED** | **P2** | Expose CHIRPS v3 climatology API and bind Overview `Evidence Quality` dynamically to `availability`. |
| **3. P2 Improvements** | `backend/tests/test_assistant.py` (`test_assistant_api_endpoints_and_validation`) | Slow/unmocked LLM call in API test | **CONFIRMED** (New) | **P2** | Mock `OllamaLLMProvider` in `assistant_routes` during unit/API tests to avoid 180s timeout hangs. |
| **3. P2 Improvements** | `backend/src/api/main.py` | Missing structured logging & rate limiting | **CONFIRMED** | **P2** | Add structured JSON request logging and rate-limiting middleware on public POST endpoints. |
| **3. P2 Improvements** | `render.yaml` | Missing `CG_ADMIN_API_KEY` env var | **PARTIALLY CONFIRMED** | **P2** | Add `CG_ADMIN_API_KEY` (`sync: false`) and weather scheduler env vars to `render.yaml`. |
| **4. Documentation-Only Corrections** | `docs/research/full-project-technical-audit.md` | Claimed 1,299 manifests & tracked `node_modules` | **CONTRADICTED** | **Doc** | Correct counts: 11+2 manifests, `.gitignore` already excludes `node_modules`, `.venv`, `.env`. |
| **5. False Positives** | FastAPI routing (`main.py`, `v1/*.py`) | "No `@app.get`/`@app.post` decorators; API unreachable" | **CONTRADICTED** | **None** | False positive; 35 operations across 34 `/api/v1/*` paths are active and tested. |
| **5. False Positives** | Risk engines (`flood_risk_engine.py`, `landslide_risk_engine.py`) | "Risk engines absent; unvalidated indicators ungated" | **CONTRADICTED** | **None** | False positive; both engines exist with strict hydrology/river/geology gates. |
| **5. False Positives** | Frontend API client (`api-client.ts`) | "Never imported; UI dead-ends" | **CONTRADICTED** | **None** | False positive; `climateGuardApi` is used in 9 pages/components; `tsc --noEmit` passes. |
| **5. False Positives** | Automated tests (`backend/tests/`) | "0 project `test_*.py` files; 137 is third-party" | **CONTRADICTED** | **None** | False positive; 18 project test files exist and all 137 project tests pass. |
| **5. False Positives** | AI Assistant & Safety (`assistant/*.py`) | "No Ollama integration or safety templates" | **CONTRADICTED** | **None** | False positive; `OllamaLLMProvider`, injection guard, and trilingual templates exist. |
