# ClimateGuard AI — Notification Database Architecture Review

**Review Date:** 2026-12-06 (`+05:30`)  
**Files Reviewed:** `backend/src/notifications/repository.py`, `backend/src/notifications/service.py`, `backend/migrations/001_notifications_sqlite.sql`, `backend/migrations/001_notifications_postgres.sql`

---

## 1. Local SQLite Implementation Review (`SQLiteNotificationRepository`)

- **Persistence Completeness:** `NotificationService` holds **zero** mutable in-memory dictionaries (`_preferences`, `_subscriptions`, `_notifications`, `_seen_idempotency_keys`, `_last_material_hash` all removed). Every operation reads/writes SQLite.
- **Transaction & Connection Safety:** `_connect()` opens a per-call connection with `isolation_level=None`, `PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = WAL`, `timeout=15.0`, explicit `BEGIN IMMEDIATE` / `COMMIT` / `ROLLBACK`, and `finally: conn.close()`.
- **Migrations:** `001_notifications_sqlite.sql` is idempotent (`CREATE TABLE IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`, `schema_migrations` version check).
- **Concurrency & Idempotency:** After fixing `SEC-05` (`INSERT OR IGNORE` on `idempotency_key UNIQUE`), concurrent duplicate warning writes return `None` idempotently without `IntegrityError`.
- **NULL Preservation:** `warning_level`, `valid_until_timestamp`, `original_text`, and `read_at` remain SQL `NULL` / Python `None`.

## 2. SQLite vs. PostgreSQL Differences & PostgreSQL Readiness

| Dimension | SQLite (`001_notifications_sqlite.sql`) | PostgreSQL (`001_notifications_postgres.sql`) |
|---|---|---|
| **Implementation Status** | **Implemented & Tested (`PASS`)** | **Stub Only (`FAIL` / `NOT_TESTED` — raises `NotImplementedError`)** |
| **JSON & Boolean Types** | `TEXT` JSON strings + `INTEGER (0/1)` | `JSONB` + native `BOOLEAN` |
| **Concurrency Model** | Single-writer `WAL` + `BEGIN IMMEDIATE` | MVCC row-level locking (`ON CONFLICT DO NOTHING` for idempotency) |
| **Driver Dependency** | `sqlite3` (Python stdlib) | `psycopg[binary]` (missing from `backend/requirements.txt`) |

### Safe PostgreSQL Implementation Plan
1. Add `psycopg[binary]>=3.2` and `psycopg_pool` to `backend/requirements.txt`.
2. Implement `PostgresNotificationRepository` using parameterized `%s` queries, `INSERT ... ON CONFLICT (idempotency_key) DO NOTHING RETURNING notification_id`, and `schema_migrations` tracking.
3. Run isolated integration tests against a local/CI PostgreSQL container before enabling `DATABASE_URL` in production.
