# ClimateGuard AI — Notification & Authentication Security Regression Report

**Report Date:** 2026-12-06 (`+05:30`)  
**Security Suite:** [`backend/tests/test_notifications_persistence_and_auth.py`](../../backend/tests/test_notifications_persistence_and_auth.py) (`7` tests)

---

## 1. Security & Concurrency Regression Tests (`7 / 7` PASS)

| Test Method | Attack / Failure Mode Verified | Status |
|---|---|---|
| `test_jwt_validation_rules` | Valid HS256 JWT, tampered signature (`401`), `alg=none` (`401`), expired `exp` (`401`), wrong `iss` (`401`), wrong `aud` (`401`) | **PASS** |
| `test_algorithm_substitution_bad_typ_and_missing_issuer_in_prod` | `RS256`/`ES256`/`HS512` substitution rejected; non-`"JWT"` `typ` (`"at+jwt"`) rejected; path-traversal `sub` (`../etc/passwd`) rejected; non-numeric `iat` rejected; `CG_ENV=production` without `CG_JWT_ISSUER`/`SUPABASE_URL` fails closed (`503`) | **PASS** |
| `test_production_mode_jwt_api_and_cross_user_isolation` | Unauthenticated (`401`), `X-User-Id` in prod (`403`), expired Bearer (`401`), `X-User-Id` spoofing ignored when Bearer JWT present, cross-user `GET`/`PATCH` isolation (`404`), missing secret (`503`) | **PASS** |
| `test_persistence_across_restart_and_null_preservation` | Preferences, subscriptions, events, `NULL` fields, and `mark_as_read` survive repository/service restart | **PASS** |
| `test_database_rollback_and_sql_injection_resistance` | Failed `CHECK` constraint rolls back `DELETE`; SQLi `' OR '1'='1` returns `[]` | **PASS** |
| `test_concurrent_updates_sqlite_wal` | `24` concurrent preference updates across `6` threads on SQLite `WAL` | **PASS** |
| `test_concurrent_duplicate_warning_writes_idempotent` | `8` concurrent threads processing the identical warning insert once (`len=1`) and return `None` idempotently (`0` `IntegrityError`s) | **PASS** |

## 2. Full Verification Commands Executed (Post-Fix)
- Backend full suite: `$env:PYTHONPATH="."; python -m pytest backend/tests -q --tb=short` → **`216 passed in 67.37s`** (`0` failed, `0` skipped).
- Frontend checks: `cd frontend; npm run typecheck; npm run lint; npm run build` → **`0` errors, `15/15` static routes built**.
