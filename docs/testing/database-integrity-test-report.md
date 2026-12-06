# ClimateGuard AI — Database & Persistence Integrity Test Report

**Audit Date:** 2026-12-06 (`+05:30`)  
**Active Persistence Engine:** Local SQLite (`data/weather.db`) via `SQLiteWeatherRepository` (`backend/src/data/weather_repository.py`)  
**Supabase / PostgreSQL Status:** Not configured (`SUPABASE_URL`, `SUPABASE_KEY`, `DATABASE_URL` all unset in `.env`); abstract `WeatherRepository` interface exists for future migration.

---

## 1. Live Production Database Inspection (`data/weather.db`, Read-Only Audit)

| Table | Verified Rows | Schema Highlights & Constraints | Live Observation Bounds | Status |
|---|---:|---|---|---|
| `weather_observations` | `1,080` (`855` past/current, `225` forecast, `0` synthetic) | `UNIQUE(station_id, observation_timestamp)`, `NOT NULL` keys, `is_forecast` / `is_synthetic` flags | `2026-11-23T00:00:00+05:30` to `2026-11-27T23:00:00+05:30` *(~240h stale; `CG_WEATHER_AUTO_COLLECT_ENABLED=false`)* | **PASS** *(Schema & integrity intact; operational data stale)* |
| `collection_runs` | `3` | `run_id PK`, `started_at`, `trigger_type`, `status` | All historical test/collect runs preserved | **PASS** |
| `station_collection_logs` | `27` | `id PK`, `run_id`, `station_id`, `status`, `records_stored` | `3 × 9` stations logged | **PASS** |

---

## 2. Isolated SQLite CRUD, Constraint & Rollback Tests (Clean Temp DB)

Executed in an isolated temporary directory without modifying `data/weather.db` (`run_system_audit.py`):

| Test Case | Verified Behaviour | Status |
|---|---|---|
| Connectivity (`repo.ping()`) | Returns `True` on healthy SQLite file | **PASS** |
| Insert, Read & `NULL` Preservation | Explicit `precipitation_mm=None` persisted as SQL `NULL` and read back as `None` (never `0.0`) while `rain_mm=0.0` remains `0.0` | **PASS** |
| Upsert Uniqueness (`(station_id, observation_timestamp)`) | Re-inserting same `(station_id, timestamp)` updates row cleanly without duplicate count (`len == 1`) | **PASS** |
| Synthetic Data Guard | Attempting to store `is_synthetic=True` raises `ValueError` | **PASS** |
| Transaction Rollback & Constraints | Failing `INSERT` violating `NOT NULL` triggers `conn.rollback()`; prior committed `DELETE` inside transaction cleanly rolled back | **PASS** |
| Collection Run & Station Log CRUD | `record_collection_run`, `record_station_log`, `get_latest_collection_run` round-trip verified | **PASS** |
| Persistence Across Restart | Re-instantiating `SQLiteWeatherRepository` on the same DB path preserves all committed records | **PASS** |

---

## 3. Critical Architectural Finding: Non-Persistent In-Memory State

- **`NotificationService` (`backend/src/notifications/service.py`) is RAM-only:** User notification preferences (`_preferences`), subscriptions (`_subscriptions`), and notification events (`_notifications`) are stored in Python in-memory dictionaries — **not** in SQLite or Supabase. All notification preferences and subscriptions are lost whenever the FastAPI server restarts. (In addition, the frontend `/notifications` page uses a single hardcoded `DEV_USER_ID = "dev-researcher-1"`.)
- **Assistant Conversation History (`backend/src/assistant/service.py`):** Session-only in-memory storage; lost on restart.
