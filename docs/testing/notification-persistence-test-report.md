# ClimateGuard AI — Notification Persistence Test Report

**Audit Date:** 2026-12-06 (`+05:30`)  
**Test Suite:** [`backend/tests/test_notifications_persistence_and_auth.py`](../../backend/tests/test_notifications_persistence_and_auth.py) & [`backend/tests/test_notifications.py`](../../backend/tests/test_notifications.py)

---

## 1. Automated Persistence Test Results (`PASS`)

| Test Case | Scope & Verified Behaviour | Status |
|---|---|---|
| `test_persistence_across_restart_and_null_preservation` | Created preferences (`si`), subscription, and notification with `NULL` fields (`warning_level=None`, `valid_until_timestamp=None`); re-instantiated `SQLiteNotificationRepository` + `NotificationService` on same DB file twice -> all preferences, subscriptions, inbox items, `NULL`s, and `mark_as_read` state survived restart | **PASS** |
| `test_database_rollback_and_sql_injection_resistance` | Failed `CHECK` constraint inside `BEGIN IMMEDIATE` rolled back `DELETE`; SQLi string `' OR '1'='1` returned `[]` safely | **PASS** |
| `test_concurrent_updates_sqlite_wal` | `24` concurrent preference updates across `6` worker threads on SQLite `WAL` mode completed with `0` lock errors | **PASS** |
| `test_notifications.py` (`6` tests) | Generation, deduplication, material update, withdrawal, expiration, opt-in guards, read/unread filtering, user isolation | **PASS** |

## 2. Live Browser Persistence Verification (`/notifications`, `PASS`)
- Saved `Preferred Language: Sinhala (si)` + `District: Ratnapura` (`PUT /api/v1/notification-preferences` HTTP `200`).
- Executed `page.reload()` -> `GET /api/v1/notification-preferences` returned `si` and `Ratnapura` from `data/notifications.db`.
- Restored clean default state (`en`, `districts: []`) and verified clean reload.

## 3. PostgreSQL / Supabase Migration Status
- `001_notifications_postgres.sql` DDL created and `PostgresNotificationRepository` wired via `DATABASE_URL`, but live PostgreSQL execution is **`NOT_TESTED`** (`psycopg` and `DATABASE_URL` not configured locally).
