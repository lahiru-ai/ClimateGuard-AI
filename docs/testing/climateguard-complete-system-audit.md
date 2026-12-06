# ClimateGuard AI — Complete System Audit Executive Report

**Audit Date:** 2026-12-06 (`Asia/Colombo`, `+05:30`)  
**Repository:** `D:\ClimateGuard AI`  
**Audit Method:** Live FastAPI + Next.js E2E browser testing, full `pytest` suite, isolated SQLite CRUD/rollback testing, security probing, live external API checks, and direct verification against codebase & scientific outputs.

---

## 1. Executive Scorecard

| Audit Dimension | Metric / Scope | Verified Result | Overall Status |
|---|---|---|---|
| **API Endpoint Inventory & Matrix** | `44` FastAPI operations (`43` paths, `6` routers) | `70 / 70` automated checks passed (`0` failures after fix) | **PASS** |
| **Backend Automated Test Suite** | `pytest backend/tests` (`33` test modules) | **`222 passed, 8 skipped`** in `115.23s` (offline; `8/8` live PostgreSQL tests passed separately in `13.95s`; `13/13` JWKS/HS256 auth tests passed) | **PASS** |
| **Frontend Build, Types & Lint** | `tsc --noEmit`, `next lint`, `next build` | All exited `0` (`15/15` static routes) | **PASS** |
| **Live Browser E2E (`1280×800` & `375×812`)** | All `12` frontend routes on `http://localhost:3000` | `0` console errors, `0` failed page loads; Leaflet stacking & sticky sidebar fixed and re-verified | **PASS** |
| **Live External APIs** | Open-Meteo Forecast & Geocoding, OpenRouteService | All `3` verified live (`200 OK`) | **PASS** |
| **Offline / Optional External Services** | Ollama LLM (`qwen3.5:9b`), Meteo WAS API, Email/Push/WhatsApp | Ollama offline (FAQ fallback **PASS**); Meteo WAS **BLOCKED** (no key); Email/Push/WhatsApp **MOCKED** (no credentials/transport) | **BLOCKED** / **MOCKED** |
| **Database Integrity (`weather.db`, `notifications.db`, & PostgreSQL 16)** | `SQLiteWeatherRepository` + `SQLiteNotificationRepository` + `PostgresNotificationRepository` (`psycopg 3.3.9`) | `7 / 7` weather DB + `8 / 8` live PostgreSQL 16 integration & SQLite parity tests passed; `001_notifications_postgres.sql` idempotent | **PASS** |
| **Scientific Validation Readiness** | Physical ground truth (Irrigation, Meteo, NBRO, DMC) | `0` institutional datasets received; all requests remain `NOT_SUBMITTED`; **no model scientifically validated** | **NOT_VALIDATED** |

---

## 2. Bugs Found and Fixed During This Audit

| ID | Severity | Defect & Root Cause | Minimal Fix & Regression Verification |
|---|---|---|---|
| **`BUG-01`** | **MEDIUM** | `test_post_journey_report_endpoint_and_errors` failed after `16:00 SLST` (`T24:00`+ invalid ISO timestamp from string formatting in `_synthetic_open_meteo_batch_item`). | Replaced string hour addition with `timedelta(hours=i)` anchored on active `COLOMBO_TZ` date in `backend/tests/test_journey_weather.py`. Re-ran `pytest`: `209 passed`. |
| **`BUG-02`** | **MEDIUM** | `POST /api/v1/assessments/flood`, `/landslide`, `/combined` accepted out-of-Sri-Lanka coords (`13.08, 80.27` Chennai) with `200 OK`. | Added `SriLankaBoundaryValidator.validate()` check in `AssessmentService._build_feature_vector` (`backend/src/services/assessment_service.py`) + regression test in `test_api_v1.py`. Verified HTTP `400`. |
| **`BUG-03`** | **HIGH / MEDIUM** | `LeafletRiskMap.tsx` lacked CSS stacking isolation (`isolate z-0`), allowing Leaflet map controls (`z-400+`) to overlap the sticky `<header>` (`z-20`) and open mobile drawer (`z-40`). | Added `isolate z-0` to `LeafletRiskMap` container (`frontend/src/components/LeafletRiskMap.tsx`); re-verified live at `1280×800` and `375×812`. |
| **`BUG-04`** | **LOW** | Desktop `<aside>` sidebar in `AppShell.tsx` used `lg:static`, leaving a blank `256px` left column when scrolling long pages. | Updated to `lg:sticky lg:top-0 lg:h-screen lg:shrink-0`; re-verified live on `/risk-map`, `/notifications`, `/about`. |

---

## 3. Most Important Remaining Issues & Limitations

1. **CRITICAL (Scientific):** Zero models (`FloodRiskEngine`, `LandslideRiskEngine`) are scientifically validated against physical Irrigation river gauges, Department of Meteorology rain gauges, or NBRO GPS landslide inventories (`5/5` P0/P1/P2 institutional requests remain `NOT_SUBMITTED`).
2. **HIGH (Live Auth & Managed Deployment Credentials):** Production HS256 and asymmetric JWKS (`ES256`/`RS256`) JWT verification, caching/rotation, cross-user isolation, and `PostgresNotificationRepository` (against isolated `PostgreSQL 16.16`) are implemented and verified locally, but live hosted Supabase Auth (`SUPABASE_URL`, `SUPABASE_JWT_SECRET`) and managed production `DATABASE_URL` remain **`BLOCKED` / `NOT_TESTED`** pending authorized project credentials.
3. **HIGH (Live Weather Freshness):** `data/weather.db` latest observation is `2026-11-27T23:00+05:30` (~`240h` stale) because `CG_WEATHER_AUTO_COLLECT_ENABLED=false` (while live `/weather/explore` and `/risk-map/point` fetch real-time Open-Meteo dynamically).
4. **MEDIUM (External Dependencies):** Ollama (`qwen3.5:9b`), Meteo WAS API (`METEO_WAS_API_KEY`), SMTP Email, Web Push VAPID, and WhatsApp Business API are unavailable/unconfigured locally; fallback modes and safety blocks work cleanly.
5. **MEDIUM (UI Coverage & Rate Limiting):** `/rainfall-analytics` is still an empty-state placeholder (new national CHIRPS climatology/extreme CSVs and GeoTIFFs are offline research assets not yet connected to UI endpoints), there is no frontend login or admin trigger UI, and FastAPI has no per-IP HTTP rate limiting middleware.

---

## 4. Exact Verification Commands Executed (Final State)

- Backend offline suite: `$env:PYTHONPATH="."; python -m pytest backend/tests -q --tb=short` → **`217 passed, 8 skipped in 83.00s`** (live PostgreSQL tests skipped when `CG_TEST_POSTGRES_URL` is unset)
- Live PostgreSQL 16 integration & parity suite: `$env:PYTHONPATH="."; $env:CG_TEST_POSTGRES_URL="..."; .\.venv\Scripts\python.exe -m pytest backend\tests\test_postgres_live_integration.py -v --tb=short` → **`8 passed in 10.90s`** (see [`postgres-live-integration-report.md`](./postgres-live-integration-report.md) and [`sqlite-postgres-parity-report.md`](./sqlite-postgres-parity-report.md))
- Comprehensive API/DB/External/Security script: `$env:PYTHONPATH="."; python ...\scratch\run_system_audit.py` → **`70 / 70` API checks passed (`0` failed), `7 / 7` SQLite CRUD passed**
- Frontend checks: `cd frontend; npm run typecheck; npm run lint; npm run build` → **`0` errors, `15/15` static routes built**
- Live browser E2E (`http://localhost:3000` + `http://127.0.0.1:8000`): Verified all `12` routes on desktop (`1280×800`) and mobile (`375×812`) with `0` JS console errors and re-verified after all UI fixes.

*(Detailed per-domain deliverables: [`complete-api-inventory.md`](./complete-api-inventory.md), [`backend-functional-test-report.md`](./backend-functional-test-report.md), [`frontend-functional-test-report.md`](./frontend-functional-test-report.md), [`external-api-integration-report.md`](./external-api-integration-report.md), [`database-integrity-test-report.md`](./database-integrity-test-report.md), [`security-audit-report.md`](./security-audit-report.md), [`end-to-end-test-report.md`](./end-to-end-test-report.md), and [`complete-system-test-results.json`](../../data/manifests/complete-system-test-results.json).)*
