# ClimateGuard AI — Persistent Notification Storage Architecture

**Date:** 2026-12-06 (`+05:30`)  
**Repository Layer:** [`backend/src/notifications/repository.py`](../../backend/src/notifications/repository.py)  
**Service Layer:** [`backend/src/notifications/service.py`](../../backend/src/notifications/service.py)  
**Migrations:** [`001_notifications_sqlite.sql`](../../backend/migrations/001_notifications_sqlite.sql), [`001_notifications_postgres.sql`](../../backend/migrations/001_notifications_postgres.sql)

---

## 1. Architecture Overview

`NotificationService` delegates all state storage to an abstract `NotificationRepository`:
- **Local Development (`DATABASE_URL` unset):** Uses `SQLiteNotificationRepository` (`data/notifications.db`, configurable via `CG_NOTIFICATIONS_DB_PATH`) with `WAL` journal mode, `15.0s` lock timeout, and `BEGIN IMMEDIATE` / `COMMIT` / `ROLLBACK` transactions.
- **Production PostgreSQL / Supabase (`DATABASE_URL=postgres://...` or `postgresql://...`):** Selects `PostgresNotificationRepository` (requires `psycopg`; raises an explicit `RuntimeError` if `psycopg` is missing rather than silently falling back to RAM).

## 2. Versioned Schema (`001_notifications`)

1. `schema_migrations (version PK, applied_at)`: Tracks applied migration versions idempotently.
2. `notification_preferences (user_id PK, ..., preferred_language CHECK('en','si','ta'), explicit_external_opt_in, updated_at)`: Upserted atomically via `ON CONFLICT(user_id) DO UPDATE`.
3. `notification_subscriptions (subscription_id PK, user_id, channel CHECK(...), ..., active, created_at)` with index `idx_notif_subs_user (user_id, created_at DESC)`.
4. `notification_events (notification_id PK, user_id, idempotency_key UNIQUE, ..., warning_level NULL, valid_until_timestamp NULL, original_text NULL, read, read_at NULL, delivery_records)` with indexes `idx_notif_events_user_created` and `idx_notif_events_user_read`.
5. `notification_warning_state (user_id, warning_id, last_material_hash, updated_at, PRIMARY KEY(user_id, warning_id))`: Updated atomically inside `save_event_and_state` alongside `notification_events`.

## 3. Data Integrity Rules
- Missing/nullable fields (`warning_level`, `valid_until_timestamp`, `original_text`, `read_at`) are stored as SQL `NULL` and returned as `None` (never `0` or empty string).
- All queries and mutations filter by authenticated `user_id` (`WHERE ... AND user_id = ?`).
