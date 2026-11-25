# Architecture Specification: ClimateGuard AI

## 1. System Vision
ClimateGuard AI is an AI-powered disaster risk intelligence platform for Sri Lanka, focusing on selected areas of the **Kalu Ganga (කළු ගඟ)** basin spanning Ratnapura and Kalutara districts.

## 2. Core Modules
1. **Environmental Data Collection & Preprocessing**:
   - Live NWP weather estimates (precipitation, soil moisture, temperature) via Open-Meteo Forecast API (`precipitation_unit=mm`, `timezone=Asia/Colombo`).
   - Strict separation between live NWP remote estimates (`remote_estimate`) and explicitly labelled `SYNTHETIC` test fixtures (`is_synthetic=True`).
   - Rigorous data catalog with SHA-256 audit hashes, CC-BY 4.0 attribution, and 4-tier data classification.
2. **Geographical Data Processing (`backend/src/gis/`)**:
   - `study_area_validator.py`: GeoJSON geometry validation (ring closure, self-intersection, CRS, WGS84 bounds, geodesic area via PyProj/Shapely or spherical excess).
   - `spatial_processor.py`: Reproducible DEM inspection, CRS & NoData validation, polygon clipping, Horn (1981) 3×3 slope (degrees) and aspect (azimuth), and Topographic Wetness Index ($\text{TWI} = \ln(a / \tan\beta)$) requiring explicit flow accumulation input.
   - Supports Rasterio/GeoTIFF in Python 3.11/3.12 GIS environments and ESRI ASCII Grid (`.asc`) + JSON sidecar metadata via NumPy.
   - Day 2 verified Copernicus DEM GLO-30 tile coverage (`N06E079`, `N06E080`); real GeoTIFF rasters remain to be downloaded via Copernicus Data Space Ecosystem.
3. **Feature Engineering & Historical Baseline (`backend/src/features/`, `backend/src/data/historical_baseline.py`)**:
   - `feature_schema.py`: Documented feature schema registry (`FEATURE_SCHEMA_REGISTRY`), 5 provenance labels (`observed`, `satellite_estimated`, `model_estimated`, `historical_event_record`, `synthetic_test_data`), and strict structural separation between `FeatureVector` (model inputs) and `HistoricalEventRecord` (labels).
   - `data_quality.py`: Timestamp normalization (`+05:30`), unit conversion (`mm`), physical bounds checks, duplicate detection, resolution consistency, and `assert_no_feature_leakage` temporal/field safeguards.
   - `feature_engineer.py`: Strictly causal rolling rainfall windows (`1h`, `3h`, `6h`, `24h`, `72h`), 7-day Antecedent Precipitation Index (`api_7d_mm`), and gated `twi` (populated only when valid slope and positive flow accumulation exist).
   - `historical_baseline.py`: Reproducible historical rainfall and disaster-record ingestion structure (`BaselineManifest`), never inventing records or converting missing archives into negative events.
4. **Flood Risk Assessment Engine (`backend/src/models/flood_risk_engine.py`)**:
   - `FloodRiskEngine`: Explainable, confidence-aware flood risk prototype evaluating 4 separate indicators (`rainfall_intensity`, `accumulated_rainfall`, `terrain_drainage_context`, `historical_flood_evidence`) with configurable `ProvisionalFloodWeights` (`PROVISIONAL_RESEARCH_ASSUMPTION`).
   - Runs in reduced-capability mode when real DEM or verified river geometry is absent, and strictly distinguishes `EvidenceQuality` (`Insufficient`, `Low`, `Moderate`, `High`) from flood probability.
   - Internal prototype categories (`Insufficient Data`, `Low`, `Moderate`, `Elevated`, `High`) with `is_official_warning=False` and mandatory disclaimer.
5. **Landslide Risk Assessment Engine (`backend/src/models/landslide_risk_engine.py`)**:
   - `LandslideRiskEngine`: Explainable, confidence-aware landslide risk prototype evaluating 6 separate indicators (`rainfall_intensity`, `antecedent_rainfall_wetness`, `slope_and_terrain`, `soil_and_geological_context`, `land_cover_context`, `historical_landslide_evidence`) with configurable `ProvisionalLandslideWeights`.
   - Includes separate informational `NBROReferenceCheck` (`is_official_warning=False`), reduced-capability mode when DEM/soil/geology/land-cover are absent, and strict separation of `EvidenceQuality` from landslide probability.
6. **Model Evaluation & Uncertainty Reporting (`backend/src/models/evaluation.py`, `backend/src/models/uncertainty.py`)**:
   - `ModelEvaluator`: Binary classification & event-detection metrics (`confusion_matrix`, `precision`, `recall`, `f1_score`, `specificity`, `balanced_accuracy`, `false_alarm_rate`, `missed_event_rate`, `detection_lead_time_hours`), gating probabilistic metrics (`NOT_APPLICABLE`) until calibrated probabilities exist.
   - `ValidationSplitter`: Chronological, rolling-origin, event-grouped, and spatial-holdout splitters preventing leakage.
   - `UncertaintyReporter`: Structured uncertainty reports separating evidence quality, model uncertainty, prediction probability status, operational warning status, and 7 evaluation dimensions; plus cross-engine consistency checks across flood and landslide outputs.
7. **FastAPI Core Backend (`backend/src/api/`, `backend/src/services/assessment_service.py`)**:
   - `main.py`: FastAPI entry point with OpenAPI (`/docs`, `/redoc`), environment-driven CORS (`config.py`), and safe exception handlers (never exposing stack traces).
   - `schemas.py`: Strict Pydantic v2 request/response models (`extra="forbid"`, coordinate/unit/numeric-bound validation, preventing client-side spoofing of server verification flags).
   - `v1/routes.py` & `assessment_service.py`: Thin routes delegating to `AssessmentService` (`/api/v1/health`, `/api/v1/info`, `/api/v1/assessments/flood`, `/api/v1/assessments/landslide`, `/api/v1/assessments/combined`, `/api/v1/data/availability`, `/api/v1/gis/study-area`).
8. **Next.js Frontend & Interactive GIS Dashboard (`frontend/`)**:
   - Next.js 15 App Router, TypeScript, Tailwind CSS, Lucide icons, and Leaflet / React Leaflet (`ssr: false` dynamic import).
   - `src/lib/types.ts` & `src/lib/api-client.ts`: Strictly typed Fetch client using `NEXT_PUBLIC_API_BASE_URL` for `/health`, `/info`, `/data/availability`, `/gis/study-area`, `/assessments/flood`, `/assessments/landslide`, and `/assessments/combined`.
   - `src/components/LeafletRiskMap.tsx` & `src/app/risk-map/page.tsx`: Interactive OpenStreetMap basemap with zoom/pan/fullscreen/zoom-to-study-area, dashed unverified AOI GeoJSON polygon, unverified reference markers, honest disabled layer controls (River Network, DEM Elevation, Slope), neutral map legend, and single-point flood/landslide assessment panel.
8. **Multilingual AI Assistant (`backend/src/assistant/`, `frontend/src/app/assistant/page.tsx`)**:
   - `language.py`: Unicode script detection (`en`, `si`, `ta`), manual override, and conversation language consistency.
   - `safety.py`: Enforces 10 mandatory disaster-information safety rules, prompt-injection defense, DMC `117` guidance, and trilingual disclaimers.
   - `context_retriever.py`: Grounds responses in verified `WarningService`, `AssessmentService`, `HistoricalBaselinePipeline`, and `NBRO_THRESHOLDS` without inventing missing data.
   - `llm_provider.py` & `service.py`: Modular `LLMProvider` + `OllamaLLMProvider` (configurable via `OLLAMA_MODEL` / `OLLAMA_BASE_URL` / `OLLAMA_TIMEOUT_SECONDS`, default `qwen3.5:9b` at `http://127.0.0.1:11434`), with honest trilingual `fallback_no_llm` / `timeout_fallback` when Ollama is unavailable.
   - FastAPI endpoints: `POST /api/v1/assistant/chat`, `GET /api/v1/assistant/health`, `GET /api/v1/assistant/suggestions`.
9. **Official Disaster Warning Information Centre (`backend/src/services/warning_service.py`, `frontend/src/app/warning-centre/page.tsx`)**:
   - Normalized `OfficialWarningRecord` model preserving issuing authority, hazard type, original language (`en`, `si`, `ta`), original bulletin URL, validity window, and explicit status (`active`, `expired`, `withdrawn`, `unknown`).
   - FastAPI endpoints: `GET /api/v1/warnings`, `GET /api/v1/warnings/summary`, `GET /api/v1/warnings/sources`, `GET /api/v1/warnings/{warning_id}`.
   - Frontend `/warning-centre` with status overview counts, hazard/authority/district/status filters, DMC `117` hotline, and strict separation from ClimateGuard AI prototype assessments.
10. **Notification Interface & Alert Delivery Foundation (`backend/src/notifications/`, `frontend/src/app/notifications/page.tsx`)**:
    - `models.py` & `service.py`: Separates notification generation (strictly from verified `OfficialWarningRecord`s; blocks prototype assessments and synthetic fixtures) from channel delivery (`InAppDeliveryAdapter`, `EmailDeliveryAdapter`, `WebPushDeliveryAdapter`, `WhatsAppDeliveryAdapter`), with SHA-256 idempotency keys and explicit opt-in preferences.
    - `meteo_connector.py`: Backend-only connector for `https://was.meteo.gov.lk/api` (`X-API-Key` via `METEO_WAS_API_KEY` env var, rate-limited `>=60s`).
    - `notifications_routes.py`: User-scoped endpoints (`/api/v1/notifications`, `/unread-count`, `/{id}/read`, `/notification-preferences`, `/notification-subscriptions`) guarded by `X-User-Id`.
