# ClimateGuard AI — Production Authentication & Authorization Architecture

**Date:** 2026-12-06 (`+05:30`)  
**Auth Module:** [`backend/src/api/auth.py`](../../backend/src/api/auth.py)  
**Protected Router:** [`backend/src/api/v1/notifications_routes.py`](../../backend/src/api/v1/notifications_routes.py)

---

## 1. Authentication Modes

| Environment (`CG_ENV`) | Accepted Credentials | `X-User-Id` Behaviour | Unconfigured JWT Secret |
|---|---|---|---|
| `production` | `Authorization: Bearer <HS256 JWT>` | **Rejected (`403 Forbidden`)** when sent without Bearer; **ignored** if Bearer is also sent | **Fails closed (`503`)** on Bearer requests |
| `development` (default) | `Authorization: Bearer <HS256 JWT>` (verified if sent), OR dev `X-User-Id` header | Allowed **only** in development when no Bearer token is supplied | Falls back to dev `X-User-Id` if no Bearer token sent (`503` if Bearer sent without secret) |

## 2. JWT Verification Pipeline (`verify_hs256_jwt`)
1. Splits 3-part compact JWS (`header.payload.signature`).
2. Strictly enforces header `alg == "HS256"` (rejecting `"none"`, `"RS256"`, or algorithm-confusion headers with `401`).
3. Verifies HMAC-SHA256 signature using constant-time `hmac.compare_digest` against `SUPABASE_JWT_SECRET` or `CG_JWT_SECRET` (never hardcoded).
4. Enforces `exp` (strictly `now < exp`), optional `nbf` (`now >= nbf`), `iss` (`CG_JWT_ISSUER` or `<SUPABASE_URL>/auth/v1`), `aud` (`CG_JWT_AUDIENCE`, default `"authenticated"` when Supabase env vars set), and valid `sub` (`^[A-Za-z0-9_.:@-]{1,128}$`).
5. Derives canonical `user_id` exclusively from `claims["sub"]`.

## 3. Live Supabase Status
- `SUPABASE_URL`, `SUPABASE_JWT_SECRET`, and `DATABASE_URL` are **not configured** in the local `.env`. All JWT verification tests used synthetic HS256 test tokens; live Supabase Auth remains **`NOT_TESTED` / `BLOCKED`** pending project credentials.
