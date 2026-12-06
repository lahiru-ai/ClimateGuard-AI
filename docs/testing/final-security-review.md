# ClimateGuard AI — Final Consolidated Security Review

**Audit Date:** 2026-12-06 (`Asia/Colombo`, `+05:30`)  
**Scope:** Authentication (`HS256`, `ES256`, `RS256`, JWKS caching/rotation), authorization, CORS, HTTPS enforcement, secret management, input/SQLi validation, and error masking.

---

## 1. Authentication & JWKS Verification Assessment

- **Cryptographic Libraries:** `PyJWT 2.15.1` + `cryptography 51.0.1` (`backend/requirements.txt`); no manual cryptographic primitives.
- **Algorithm Separation & Anti-Downgrade:** `verify_hs256_jwt` and `verify_jwks_jwt` (`backend/src/api/auth.py`) are strictly separated. When `CG_JWT_SIGNING_STRATEGY=jwks` or `CG_JWT_JWKS_URL` is configured, HS256 tokens are rejected (`HTTP 401`) even if `SUPABASE_JWT_SECRET` is also set.
- **JWKS Caching & Refresh Throttling Assessment:**
  - `JWKSCache` bounds URLs (`max_urls=8`) and keys per URL (`max_keys=32`), clears stale keys on TTL expiry (`CG_JWKS_CACHE_TTL_SECONDS=300`), and enforces `CG_JWKS_REFRESH_COOLDOWN_SECONDS=30` on unknown `kid`s.
  - **Throttling Tradeoff Finding (`HIGH-01`):** Because `last_refresh_attempt_at` is tracked per JWKS URL bucket, an attacker probing with a forged unknown `kid` immediately before key rotation can trigger the `30s` cooldown, causing legitimate tokens signed with a newly rotated `kid` to be rejected (`401`) for up to `30s`. This is an intentional fail-closed DoS protection; Supabase's standard practice of pre-publishing new public keys in `.well-known/jwks.json` before signing tokens mitigates this in normal operation.

---

## 2. Security Findings Register

| ID | Severity | Evidence & Affected Files | Impact | Recommended Remediation |
|---|---|---|---|---|
| **`SEC-01`** | **HIGH** | [`backend/src/api/auth.py`](../../backend/src/api/auth.py): `JWKSCache` per-URL 30s refresh cooldown | Forged unknown-`kid` traffic right before rotation can delay acceptance of a newly rotated `kid` for up to `30s` | Pre-publish new JWKS keys before rotation; optionally lower `CG_JWKS_REFRESH_COOLDOWN_SECONDS` to `5–10s` behind rate limiting |
| **`SEC-02`** | **HIGH** | [`backend/src/api/auth.py`](../../backend/src/api/auth.py): `SUPABASE_URL`, `CG_JWT_ISSUER` unconfigured locally | Live hosted Supabase Auth remains **`NOT_TESTED`** | Configure `CG_ENV=production`, `CG_JWT_SIGNING_STRATEGY=jwks`, HTTPS `SUPABASE_URL`, and `CG_JWT_ISSUER` in deployment |
| **`SEC-03`** | **HIGH** | [`backend/src/api/main.py`](../../backend/src/api/main.py): No per-IP HTTP rate limiting middleware | Public endpoints (`/assessments/*`, `/weather/explore`, `/assistant/chat`) are exposed to request flooding | Enforce rate limiting at reverse proxy / API gateway (and/or FastAPI middleware) before public hosting |
| **`SEC-04`** | **MEDIUM** | `frontend/package.json` (`next@15.5.29`): `npm audit --omit=dev` reports `2` advisories (`1` moderate, `1` high, including `postcss` `.map` disclosure) | Low-to-moderate risk in Next.js build/static serving | Evaluate upgrading to `next@16.x` when ready for a major framework upgrade |
| **`SEC-05`** | **LOW** | `backend/src/api/main.py`: `docs_url`, `redoc_url`, `openapi_url` disabled when `CG_ENV=production` | Verified returning `404` in production | Maintain `CG_ENV=production` in hosted deployments |

---

## 3. Verified Security Controls

- **Production Fail-Closed (`CG_ENV=production`):** Verified `X-User-Id` returns `403`, missing `Authorization` returns `401`, missing `CG_JWT_ISSUER` returns `503`, and non-HTTPS JWKS URLs return `503`.
- **Cross-User Isolation:** Verified across SQLite, PostgreSQL `16.16`, HS256, ES256, and RS256 (`404` on cross-user subscription/notification access).
- **SQL Injection & Error Masking:** Parameterized SQL used in both `SQLiteNotificationRepository` and `PostgresNotificationRepository`; `PostgresNotificationRepository` redacts DSN passwords in `RuntimeError`; FastAPI `unhandled_exception_handler` masks 500 tracebacks.
