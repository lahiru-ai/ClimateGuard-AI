# ClimateGuard AI — PostgreSQL Notification Repository Architecture

**Date:** 2026-12-06 (`+05:30`)  
**Implementation:** [`PostgresNotificationRepository`](../../backend/src/notifications/repository.py)  
**Migration:** [`001_notifications_postgres.sql`](../../backend/migrations/001_notifications_postgres.sql)  
**Dependencies:** `psycopg[binary]>=3.2.0`, `psycopg-pool>=3.2.0` (`backend/requirements.txt`)

---

## 1. Repository & Connection Lifecycle

- `NotificationService` inspects `DATABASE_URL`: when `postgres://` or `postgresql://` is set, it instantiates `PostgresNotificationRepository(database_url)` — **never silently falling back to SQLite**.
- Uses `psycopg 3` (`dict_row`, `Jsonb` adapters) with `psycopg_pool.ConnectionPool` (`min_size=1`, `max_size=5`, `timeout=10.0`) when `psycopg_pool` is installed, or managed per-call `psycopg.connect(..., connect_timeout=10)` with `try/finally: conn.close()`.
- Database errors (`psycopg.Error`) are caught inside `_connect()` and re-raised as `RuntimeError("PostgreSQL database operation failed (<ErrorType>).")` without exposing connection strings, passwords, or stack traces.

## 2. Transaction & Concurrency Behaviour

- `initialize()` runs `001_notifications_postgres.sql` inside `with conn.transaction():` and records `"001_notifications"` in `schema_migrations` idempotently.
- `upsert_preferences` uses `INSERT ... ON CONFLICT (user_id) DO UPDATE`.
- `save_event_and_state` executes `INSERT INTO notification_events ... ON CONFLICT (idempotency_key) DO NOTHING RETURNING notification_id` and updates `notification_warning_state` atomically inside a single transaction, returning `None` cleanly on concurrent duplicate writes.
- `mark_as_read` uses `SELECT ... FOR UPDATE` inside `conn.transaction()` to prevent lost updates.
- `list_notifications` supports parameterized `LIMIT %s OFFSET %s` pagination, matching `SQLiteNotificationRepository`.

## 3. Configuration, Startup & Operations

- **Environment Variable:** `DATABASE_URL=postgresql://<user>:<password>@<host>:5432/<db>?sslmode=require` (stored in `.env` or secret manager, never committed).
- **Startup & Migration:** Calling `NotificationService()` (or `PostgresNotificationRepository(DATABASE_URL)`) automatically applies `001_notifications_postgres.sql` idempotently.
- **Backup & Recovery:** Enable automated point-in-time recovery (PITR) / daily `pg_dump` snapshots on the managed PostgreSQL/Supabase database; `schema_migrations` tracks applied DDL versions.
