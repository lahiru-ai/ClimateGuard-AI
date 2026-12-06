# ClimateGuard AI — SQLite vs PostgreSQL Parity Report

**Verification Date:** 2026-12-06 (`Asia/Colombo`, `+05:30`)  
**Test Module:** [`backend/tests/test_postgres_live_integration.py`](../../backend/tests/test_postgres_live_integration.py) (`test_sqlite_postgres_parity`)

---

## 1. Parity Scope

Both [`SQLiteNotificationRepository`](../../backend/src/notifications/repository.py) and [`PostgresNotificationRepository`](../../backend/src/notifications/repository.py) implement [`NotificationRepository`](../../backend/src/notifications/repository.py). The parity suite executed an identical sequence of operations against a fresh SQLite database and the live PostgreSQL `16.16` test database and asserted deep equality (`assert sqlite_out == pg_out`) across all serialized outputs.

---

## 2. Behavior Comparison Matrix

| Operation / Edge Case | SQLite Behavior | PostgreSQL Behavior | Parity |
|---|---|---|---|
| Missing user preferences (`get_preferences`) | Returns `None` | Returns `None` | **MATCH** |
| Preference upsert & reload (`upsert_preferences`) | Returns and persists `UserNotificationPreferences` | Returns and persists `UserNotificationPreferences` (JSONB arrays + boolean) | **MATCH** |
| Subscription create / list / owner-scoped delete | Owner delete `True`; cross-user delete `False` | Owner delete `True`; cross-user delete `False` | **MATCH** |
| `save_event_and_state` (first insert vs duplicate `idempotency_key`) | Returns `NotificationEvent` on insert, `None` on duplicate | Returns `NotificationEvent` on insert (`RETURNING`), `None` on conflict (`ON CONFLICT DO NOTHING`) | **MATCH** |
| Optional `NULL` fields (`warning_level`, `valid_until_timestamp`, `original_text`, `read_at`) | Preserved as Python `None` | Preserved as Python `None` | **MATCH** |
| `has_idempotency_key` & `get_last_material_hash` | Exact boolean / hash / `None` match | Exact boolean / hash / `None` match | **MATCH** |
| `get_unread_count` & `mark_as_read` (owner vs non-owner) | Cross-user returns `None`; owner returns updated `NotificationEvent` | Cross-user returns `None`; owner returns updated `NotificationEvent` | **MATCH** |
| `list_notifications` (`unread_only`, `hazard_type`, `limit`, `offset`) | Ordered `created_at DESC`, exact slice & filter parity | Ordered `created_at DESC`, exact slice & filter parity | **MATCH** |

---

## 3. Documented Implementation Differences (Non-Behavioral)

- **`close()` lifecycle:** `PostgresNotificationRepository` exposes `close()` to shut down its `psycopg_pool.ConnectionPool`; `SQLiteNotificationRepository` opens short-lived per-operation connections and does not define `close()`.
- **Timestamp / JSON storage:** SQLite stores JSON lists as `TEXT` and booleans as `INTEGER (0/1)`; PostgreSQL uses native `JSONB` and `BOOLEAN`, normalized back to identical Python `list` and `bool` types in repository models.
