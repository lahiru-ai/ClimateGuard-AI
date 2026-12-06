# ClimateGuard AI — Security & Reliability Audit Report

**Audit Date:** 2026-12-06 (`+05:30`)  
**Scope:** Authentication, authorization boundaries, input validation, injection/XSS/path traversal, CORS, secret isolation, error handling, and production hardening.

---

## 1. Security Control Verification Matrix

| Control Area | Tested Behaviour | Verified Result | Status |
|---|---|---|---|
| **Temporary User Auth Enforcement (`X-User-Id`)** | Missing `X-User-Id` (`401`), malformed/SQLi header `admin' OR '1'='1` (`401`), cross-user `DELETE` isolation (`404`) | Properly rejected / isolated per `user_id` via `^[A-Za-z0-9_-]{1,64}$` | **PASS** |
| **Production Mode Blocks Temp Auth** | Set `CG_ENV=production`: `GET /api/v1/notifications` with `X-User-Id` -> HTTP `403` (`restricted in production`) | Temporary dev header is strictly rejected in production; `/docs`, `/redoc`, `/openapi.json` return `404` | **PASS** |
| **Admin Endpoint Auth (`POST /api/v1/weather/collect`)** | Missing `X-Admin-Key` or invalid `X-Admin-Key` (`definitely_wrong_key`) | `hmac.compare_digest` returns `403 Forbidden` (or `503` when `CG_ADMIN_API_KEY` unset) | **PASS** |
| **CORS & Header Restriction** | `CG_ENV=development` vs `CG_ENV=production` in `main.py` / `config.py` | Production restricts `allow_origins=[]` unless configured, strips `X-User-Id` from allowed headers, `allow_credentials=False` | **PASS** |
| **Input & Boundary Validation** | Missing fields (`422`), out-of-range coords (`422`), extra unpermitted fields (`422`), invalid dates (`400`), out-of-Sri-Lanka coords on `/assessments/flood` (`400` after fix) | Strict Pydantic `extra="forbid"` + coordinate validation | **PASS** |
| **SQL Injection Resistance** | Parameterized queries in `SQLiteWeatherRepository`; SQLi payloads in `/gis/districts?district=' OR 1=1--` and `X-User-Id` | Handled safely with `404` / `401` | **PASS** |
| **Path Traversal Resistance** | `GET /api/v1/gis/terrain/..%2F..%2F.env` | Station lookup only checks dict keys; returns `404` | **PASS** |
| **Error Stack-Trace Leakage** | Global `@app.exception_handler(Exception)` in `main.py` | Returns generic JSON `500 InternalServerError` without tracebacks or internal file paths | **PASS** |
| **Secret Isolation** | Inspected `.env` handling & client code (`api-client.ts`) | Backend-only secrets (`OPENROUTESERVICE_API_KEY`, `CG_ADMIN_API_KEY`, etc.) never exposed to frontend | **PASS** |

## 2. Remaining Security & Reliability Gaps (Severity Classified)

1. **`HIGH` — No Real Production User Auth Provider Configured Yet:** When `CG_ENV=production`, all `/notifications` and `/notification-preferences` routes return `403` because JWT / Supabase Auth is not yet implemented (`X-User-Id` is a dev-only guard, hardcoded to `dev-researcher-1` in frontend `notifications/page.tsx`).
2. **`MEDIUM` — No HTTP Rate Limiting Middleware:** Beyond upstream polling guards (`MeteoWASConnector` `60s`, upstream `BoundedTTLCache`), FastAPI lacks per-IP rate limiting (e.g., `slowapi`) on `POST /api/v1/journey/*` or `/api/v1/assistant/chat`.
3. **`MEDIUM` — Notification Preferences & Subscriptions Not Persisted:** Stored in RAM only (`NotificationService`), lost on restart.
