# ClimateGuard AI — JWKS & Asymmetric JWT Authentication Test Report

**Test Date:** 2026-12-06 (`Asia/Colombo`, `+05:30`)  
**Test Module:** [`backend/tests/test_jwks_auth.py`](../../backend/tests/test_jwks_auth.py)  
**Security Architecture:** [`docs/security/supabase-jwks-authentication.md`](../security/supabase-jwks-authentication.md)

---

## 1. Test Methodology

- **Real Cryptography:** Generated fresh EC P-256 (`ES256`) and RSA-2048 (`RS256`) key pairs via `cryptography` and signed JWTs with `PyJWT` (`2.15.1`). No mocked signature verification was used.
- **Controlled Local JWKS Server:** Served real JWK sets over `http://127.0.0.1:<port>/auth/v1/.well-known/jwks.json` using `ThreadingHTTPServer` to test HTTP retrieval, caching, cooldowns, key rotation, malformed JSON, and HTTP 500 / network failures.

---

## 2. Targeted JWKS & HS256 Test Results

Command: `$env:PYTHONPATH="."; python -m pytest backend\tests\test_jwks_auth.py backend\tests\test_notifications_persistence_and_auth.py -v --tb=short` → **`13 passed in 4.75s`** (`0` failed, `0` skipped).

| Test Case | Verified Behaviors | Result |
|---|---|---|
| `test_es256_and_rs256_valid_and_invalid_signatures` | Valid `ES256` & `RS256` tokens accepted; wrong-key signatures rejected | **PASS** |
| `test_jwks_claims_validation_and_algorithm_substitution` | Rejects expired (`exp`), future (`nbf`), wrong `iss`, wrong `aud`, `typ="at+jwt"`, `alg="HS256"`, `alg="none"`, and unlisted asymmetric algs | **PASS** |
| `test_jwks_caching_cooldown_ttl_and_key_rotation` | Cache hit avoids extra fetches; unknown `kid` within cooldown does not re-fetch; rotation to `kid-v2` succeeds after cooldown and invalidates rotated-out `kid-v1`; TTL expiry re-fetches | **PASS** |
| `test_jwks_malformed_responses_and_network_failures` | Invalid JSON, missing `keys` array, HTTP `500`, and closed-port network errors all raise `JWKSFetchError` (`HTTP 503` on API) | **PASS** |
| `test_notification_endpoints_jwks_and_hs256_integration` | Notification CRUD with `ES256` & `RS256` tokens, cross-user isolation (`404` on other user's subscription), `401` on expired/malformed/downgraded HS256 token, `503`/`401`/`403` production fail-closed checks, and explicit `hs256` compatibility | **PASS** |
| `test_notifications_persistence_and_auth.py` (`8` tests) | All existing HS256, SQLite persistence, concurrency, and rollback tests | **PASS** |

---

## 3. Full Regression Results

- **Backend (`$env:PYTHONPATH="."; python -m pytest backend/tests -q --tb=short`):** **`222 passed, 8 skipped in 202.67s`** (`8` skipped are `test_postgres_live_integration.py` when `CG_TEST_POSTGRES_URL` is unset; `8/8` passed earlier against live `PostgreSQL 16.16`).
- **Frontend (`cd frontend; npm run typecheck; npm run lint; npm run build`):** All exited `0` (`15/15` static routes).

---

## 4. Category Verdicts

| Category | Verdict |
|---|---|
| **ES256 verification** | **PASS** |
| **RS256 verification** | **PASS** |
| **JWKS caching** | **PASS** |
| **Key rotation** | **PASS** |
| **HS256 compatibility** | **PASS** |
| **Production fail-closed behaviour** | **PASS** |
| **Live hosted Supabase project integration** | **NOT_TESTED** *(no authorized live Supabase project connected)* |
