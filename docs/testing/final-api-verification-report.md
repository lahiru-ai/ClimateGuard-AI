# ClimateGuard AI — Final API Verification Report

**Audit Date:** 2026-12-06 (`Asia/Colombo`, `+05:30`)  
**Scope:** Complete OpenAPI 3.1 inventory (`43` paths, `44` operations across `6` routers) + production `/docs`/`/openapi.json` disablement checks.

---

## 1. Automated Verification Summary

Executed in-process `TestClient(app)` verification across all `44` OpenAPI operations (`56` distinct endpoint, boundary, validation, auth, and production checks): **`56 / 56` passed (`0` failed)**.

| Router / Domain | Operations | Checks Executed | Status |
|---|---|---|---|
| **Core & Assessments (`/api/v1/assessments/*`, `/health`, `/info`, `/data/availability`)** | `10` | Valid manual/automatic/risk-map calls (`200`), Sri Lanka boundary rejection (`400`), malformed payload (`422`), provisional/unvalidated disclaimers | **PASS** |
| **GIS & Boundaries (`/api/v1/gis/*`)** | `9` | Basins, coverage registry, districts, national boundary, rivers, study area, terrain, station terrain (`KG-RAT` `200`, unknown `404`), watershed | **PASS** |
| **Weather, Explorer & Locations (`/api/v1/weather/*`, `/locations/search`)** | `10` | Stations, `KG-RAT` history/status/summary (`200`), unknown `404`, live Open-Meteo `/weather/explore` (`200`) & OOB (`400`), `/locations/search` (`200`), `/weather/collect` unauthenticated (`401`/`403`) | **PASS** |
| **Journey Routing (`/api/v1/journey/*`)** | `2` | `/journey/route` & `/journey/report` (`200`), out-of-Sri-Lanka origin (`400`/`422`) | **PASS** |
| **Warnings & Assistant (`/api/v1/warnings/*`, `/assistant/*`)** | `7` | Warnings list/sources/summary (`200`), unknown warning (`404`), `/assistant/health` (`Ollama qwen3.5:9b` live), `/assistant/suggestions`, `/assistant/chat` (`200`) | **PASS** |
| **Notifications (`/api/v1/notifications*`, `/notification-*`)** | `6` | Unauthenticated (`401`), dev `X-User-Id` CRUD (`200`/`201`), `PATCH /read` missing (`404`), plus live `ES256`/`RS256`/`HS256` & cross-user tests in `test_jwks_auth.py` | **PASS** |
| **Production OpenAPI Exposure (`/docs`, `/openapi.json`)** | `2` | Confirmed `404` when `CG_ENV=production` | **PASS** |

---

## 2. Integration Status Distinction

- **Live in API Checks:** Open-Meteo Forecast/Geocoding (`200`), OpenRouteService (`200`), Ollama `qwen3.5:9b` (`llm_available: true`).
- **Offline Archive:** CHIRPS v3.0, Copernicus DEM, WorldCover, SoilGrids, DesInventar.
- **Unconfigured / Mocked:** Meteo WAS API (`BLOCKED` — no key), Email/Web Push/WhatsApp (`MOCKED`), Hosted Supabase (`NOT_TESTED`).
