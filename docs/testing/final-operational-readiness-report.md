# ClimateGuard AI — Final Operational Readiness Report

**Audit Date:** 2026-12-06 (`Asia/Colombo`, `+05:30`)

---

## 1. Database Verification (SQLite & PostgreSQL 16)

| Engine | Verification Performed | Result |
|---|---|---|
| **SQLite (`data/weather.db`)** | `PRAGMA integrity_check` = `ok`; `1,080` rows across `9` Kalu Ganga stations (`2026-11-23T00:00:00+05:30` to `2026-11-27T23:00:00+05:30`) | **PASS** *(station cache stale ~9 days; `CG_WEATHER_AUTO_COLLECT_ENABLED=false`)* |
| **SQLite (`data/notifications.db`)** | `SQLiteNotificationRepository` WAL mode, CRUD, concurrency, rollback, restart persistence (`test_notifications_persistence_and_auth.py`) | **PASS** |
| **PostgreSQL (`16.16` isolated container)** | `001_notifications_postgres.sql` idempotent DDL + `test_postgres_live_integration.py` (`8 passed in 13.95s` across all 13 methods, concurrency, rollback, NULLs, restart, parity) | **PASS (Isolated Test)** |

---

## 2. Operational Controls & Gaps

| Control | Current State | Severity | Remediation |
|---|---|---|---|
| **Health Checks** | `/api/v1/health`, `/api/v1/weather/status`, `/api/v1/assistant/health` verified `200` | **LOW** | Wire load-balancer probe to `/api/v1/health` |
| **CORS & HTTPS** | `CG_ENV=production` defaults `cors_allowed_origins=[]` and enforces `https://` JWKS URLs | **LOW** | Set explicit `CG_CORS_ORIGINS` for production frontend origin |
| **Rate Limiting** | No per-IP HTTP rate limiting middleware in FastAPI | **HIGH** | Add gateway/reverse-proxy or FastAPI rate limiting before public launch |
| **Backup & Recovery** | No automated backup schedule or tested restore drill for `weather.db` / `notifications.db` / managed PostgreSQL | **HIGH** | Configure automated `pg_dump` (or managed Supabase PITR) and periodic restore verification |
| **Dependency Hygiene** | `pip check` clean (`No broken requirements found`); `npm audit --omit=dev` has `2` advisories (`1` moderate, `1` high in `next@15.5.29` / `postcss`) | **MEDIUM** | Plan Next.js `16.x` upgrade when breaking changes are scheduled |
| **Weather Auto-Collection** | `CG_WEATHER_AUTO_COLLECT_ENABLED=false`; `weather.db` latest row `2026-11-27` | **MEDIUM** | Enable `WeatherBackgroundScheduler` in hosted backend if station history freshness is required |
