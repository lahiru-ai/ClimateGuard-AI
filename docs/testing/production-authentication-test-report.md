# ClimateGuard AI — Production Authentication Test Report

**Audit Date:** 2026-12-06 (`+05:30`)  
**Test Suite:** [`backend/tests/test_notifications_persistence_and_auth.py`](../../backend/tests/test_notifications_persistence_and_auth.py)

---

## 1. JWT & Authorization Test Matrix

| Test Case | Verified Behaviour | Status |
|---|---|---|
| Valid HS256 JWT (`test_jwt_validation_rules`) | Valid signature, `iss`, `aud`, `exp`, `sub` accepted | **PASS** |
| Tampered Signature & `alg=none` | Both rejected with `ValueError` / HTTP `401` | **PASS** |
| Expired Token (`exp` in past) | Rejected with HTTP `401` | **PASS** |
| Invalid `iss` / `aud` | Rejected with HTTP `401` | **PASS** |
| Production Mode (`CG_ENV=production`) | Missing auth -> `401`; `X-User-Id` alone -> `403`; missing `JWT_SECRET` -> `503` (fail closed); valid Bearer JWT -> `200` | **PASS** |
| Cross-User Isolation & Spoofing Defense | Supplying Alice's Bearer JWT + `X-User-Id: prod-bob` still scopes to `prod-alice`; Bob's JWT sees `0` items and gets `404` on Alice's `notification_id` | **PASS** |
| Live Browser Invalid-Token Handling (`/notifications`) | Entering `"invalid.jwt.token"` returned HTTP `503` (`JWT verification secret is not configured`) with visible error banner | **PASS** |
| Live Supabase Auth Integration | `SUPABASE_URL` / `SUPABASE_JWT_SECRET` not configured in `.env` | **BLOCKED** / **NOT_TESTED** |

## 2. Full Regression Verification
- Complete backend suite: `$env:PYTHONPATH="."; python -m pytest backend/tests -q --tb=short` → **`214 passed in 65.26s`** (`0` failed, `0` skipped).
- Frontend checks: `npm run typecheck; npm run lint; npm run build` → **`0` errors, `15/15` static routes built**.
