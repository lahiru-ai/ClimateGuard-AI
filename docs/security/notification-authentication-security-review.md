# ClimateGuard AI — Notification & Authentication Security Review

**Review Date:** 2026-12-06 (`+05:30`)  
**Scope:** Independent code-level review of `backend/src/api/auth.py`, `backend/src/api/v1/notifications_routes.py`, `backend/src/api/main.py`, `frontend/src/lib/api-client.ts`, `frontend/src/app/notifications/page.tsx`, and Supabase JWT compatibility.

---

## 1. Security Findings Register

| ID | Severity | Finding, Evidence & Affected Files | Impact | Status / Recommendation |
|---|---|---|---|---|
| **`SEC-01`** | **HIGH** | **Supabase Asymmetric JWT (`ES256`/`RS256` via `/auth/v1/jwks`) Not Supported:** Official Supabase Auth documentation confirms modern projects default to asymmetric signing keys (`ES256` ECC P-256 or `RS256`) served at `https://<project-ref>.supabase.co/auth/v1/jwks`, while `HS256` is the legacy symmetric secret system. `auth.py` (`verify_hs256_jwt`, lines 93–101) accepts only `HS256`. | Real user JWTs from a Supabase project configured with `ES256`/`RS256` signing keys will be rejected with `401`. | **OPEN (Blocked on `PyJWT[crypto]` + Supabase project config):** Add `PyJWT[crypto]>=2.9.0` + cached JWKS (`10m` TTL, `kid` lookup) with `alg` strictly allowlisted (`{"ES256", "RS256"}` for JWKS). |
| **`SEC-02`** | **HIGH** | **PostgreSQL Repository Unimplemented (`PostgresNotificationRepository`):** `backend/src/notifications/repository.py` (lines 426–484) raises `NotImplementedError` on all CRUD methods and `psycopg` is absent from `backend/requirements.txt`. | Setting `DATABASE_URL=postgresql://...` in production fails every notification request. | **OPEN (Blocked on `psycopg` & live PostgreSQL):** Implement `psycopg` queries against `001_notifications_postgres.sql` and test against a real PostgreSQL instance. |
| **`SEC-03`** | **MEDIUM** | **Missing `expected_issuer` in Production & `typ`/`iat` Validation:** Prior `auth.py` skipped `iss` validation if `CG_JWT_ISSUER` and `SUPABASE_URL` were unset in `CG_ENV=production`, and did not validate `typ` or `iat`. | Tokens from an unintended issuer could be accepted if `CG_JWT_ISSUER` was accidentally omitted in production. | **FIXED & REGRESSION-TESTED:** `auth.py` now fails closed (`503`) in production if `expected_issuer` is unset, rejects non-`"JWT"` `typ`, and validates numeric `iat`. |
| **`SEC-04`** | **MEDIUM** | **Frontend `sessionStorage` Token Exposure & Auto-Cleanup:** `notifications/page.tsx` stores optional Bearer JWTs in `sessionStorage`, which is readable by same-origin JavaScript if XSS occurs; previously, expired tokens remained in `sessionStorage` after `401`. | XSS could exfiltrate a Bearer token from `sessionStorage`; expired tokens persisted until manual clear. | **PARTIALLY MITIGATED:** Added automatic `clearSessionToken()` on `401` in `notifications/page.tsx`; full mitigation requires `HttpOnly; Secure; SameSite=Lax` cookies via backend auth exchange. |
| **`SEC-05`** | **MEDIUM** | **Concurrent Duplicate Warning Idempotency Race:** Separate read checks (`get_last_material_hash`, `has_idempotency_key`) before `save_event_and_state` in `service.py` could trigger `sqlite3.IntegrityError` under concurrent writes for the same `(user_id, warning_id)`. | Concurrent duplicate warning ingestion could raise `500` instead of returning `None`. | **FIXED & REGRESSION-TESTED:** Updated `save_event_and_state` (`repository.py`) to use `INSERT OR IGNORE` and return `None` idempotently on `idempotency_key` conflict. |
| **`SEC-06`** | **LOW** | **Missing `GET /api/v1/notification-subscriptions` Endpoint:** `list_subscriptions` exists in `service.py` and `repository.py` but has no HTTP GET route in `notifications_routes.py`. | Users cannot list their stored subscriptions via HTTP API. | **OPEN:** Add `GET /api/v1/notification-subscriptions` scoped to `user_id` if subscription UI is added. |
| **`SEC-07`** | **INFORMATIONAL** | **Production Hardening & Isolation Verified:** `CG_ENV=production` rejects `X-User-Id` (`403`), disables `/docs`/`/redoc`/`/openapi.json` (`404`), enforces `hmac.compare_digest`, blocks `alg=none`, isolates `user_id` strictly from `claims["sub"]`, and never logs secrets. | Strong baseline for HS256 JWT + local SQLite operation. | **VERIFIED** |

---

## 2. Supabase Compatibility & JWKS Architecture Assessment

- **Legacy `HS256` Projects:** Supported by `verify_hs256_jwt` when `SUPABASE_JWT_SECRET`, `SUPABASE_URL`, and `CG_JWT_AUDIENCE=authenticated` are configured (**currently `NOT_TESTED` against live Supabase**).
- **Modern `ES256`/`RS256` Projects (Recommended by Supabase):** **Not currently supported.** Production migration requires `PyJWT[crypto]` fetching JWKS from `https://<project-ref>.supabase.co/auth/v1/jwks` with a 10-minute TTL cache, `kid` key matching, strict `alg` allowlist (`ES256`/`RS256` only — never mixing symmetric `HS256` with public keys), and validation of `iss`, `aud="authenticated"`, `exp`, and `sub`.
