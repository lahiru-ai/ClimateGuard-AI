# ClimateGuard AI — Backend Functional Test Report

**Audit Date:** 2026-12-06 (`+05:30`)  
**Runtime:** Python `3.14.7`, FastAPI `0.165.0`, Pydantic `2.14.4`, Pytest `9.2.0`

---

## 1. Summary of Backend Verification

| Check Suite | Scope | Result | Status |
|---|---|---|---|
| **Full `pytest` Suite** (`$env:PYTHONPATH="."; python -m pytest backend/tests -q --tb=short`) | All `209` backend unit & integration tests across `30` test modules | **`209 passed`** in `68.02s` (`0` failed, `0` skipped) | **PASS** |
| **API Endpoint & Error Matrix** (`run_system_audit.py`) | `70` live `TestClient(app)` checks spanning all `44` FastAPI routes | **`70 / 70` checks passed** (`0` failed) | **PASS** |
| **Core Function & Science Checks** | `FloodRiskEngine`, `LandslideRiskEngine`, `CausalFeatureEngineer`, live Explorer & Geocoding | All assertions passed (`flow_accumulation_cells` & `twi` excluded when unvalidated) | **PASS** |
| **National GIS & Rainfall Research Pipelines** | National DEM (`14,580×9,000`), WorldCover (`779.5M` px), CHIRPS RNL/SAT (`16,740`/`10,531` d), Extreme Episodes (`885`/`802`), Sensitivity (`96` runs), DesInventar consolidation (`682` groups) | Previously verified with independent QA checksums & unit tests | **PASS** |

---

## 2. Reproducible Backend Defects Discovered & Fixed

1. **`BUG-01` (`MEDIUM`) — Clock-Dependent Test Failure in `backend/tests/test_journey_weather.py`:**
   - **Initial Failure:** Running the full suite after `16:00 SLST` (`datetime.now(COLOMBO_TZ).hour = 21`) caused `test_post_journey_report_endpoint_and_errors` to fail (`400 == 200`).
   - **Root Cause:** `_synthetic_open_meteo_batch_item` built timestamps using string formatting `f"2026-12-05T{(start_hour + i):02d}:00"`, emitting invalid timestamps (`T24:00`..`T28:00`) and yesterday's hardcoded date.
   - **Fix Applied:** Updated `_synthetic_open_meteo_batch_item` to advance timestamps with `datetime.timedelta(hours=i)` anchored to the active date, preserving exact assertions (`5 passed` in `test_journey_weather.py`).
2. **`BUG-02` (`MEDIUM`) — Missing Sri Lanka Territory Check on `/api/v1/assessments/{flood,landslide,combined}`:**
   - **Initial Failure:** `POST /api/v1/assessments/flood` accepted coordinates in Chennai, India (`13.08, 80.27`) with HTTP `200 OK`, inconsistent with `/api/v1/assessments/risk-map/point`, `/api/v1/weather/explore`, and `/api/v1/journey/*`.
   - **Root Cause:** `AssessmentService._build_feature_vector` only validated WGS84 global bounds `[-90, 90] × [-180, 180]`.
   - **Fix Applied:** Added `SriLankaBoundaryValidator.validate(req.latitude, req.longitude)` check in `backend/src/services/assessment_service.py` plus regression test in `backend/tests/test_api_v1.py`. Verified out-of-country coordinates return HTTP `400 InvalidInputError`.

---

## 3. Core Backend Functional Audit Results

| Domain / Function | Test Coverage & Independent Math Checks | Status |
|---|---|---|
| `FloodRiskEngine.assess` | Low vs elevated rainfall sensitivity; `None` inputs yield `Insufficient Data`; `is_official_warning=False`; unvalidated `flow_accumulation_cells` excluded | **PASS** |
| `LandslideRiskEngine.assess` | Slope + rainfall + soil moisture; `None` inputs yield `Insufficient Data`; NBRO threshold check kept separate; unvalidated `twi` excluded | **PASS** |
| `CausalFeatureEngineer` | Independent rolling 1h/3h/6h/24h/72h & 7-day API verification; causal `assert_no_feature_leakage`; missing hours preserved as `None` | **PASS** |
| `TerrainService` & `NationalGISService` | Copernicus GLO-30 `(14580, 9000)` lookup inside AOI, `None` outside AOI (`UNAVAILABLE`); `25` ADM2 districts; `EPSG:32644` river proximity (`candidate_unverified`) | **PASS** |
| `WarningService` & `NotificationService` | Empty verified warnings handled honestly; idempotency, sample-fixture guard (`BLOCKED_SAFETY_GUARD`), external opt-in enforcement | **PASS** *(in-memory notifications)* |
| `AssistantService` | Multilingual detection (`en`/`si`/`ta`), grounded FAQ fallback when Ollama is offline, disclaimer enforcement | **PASS** *(LLM offline -> fallback verified)* |
