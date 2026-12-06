# ClimateGuard AI — Supabase-Compatible JWT & JWKS Authentication Architecture

**Document Date:** 2026-12-06 (`Asia/Colombo`, `+05:30`)  
**Implementation:** [`backend/src/api/auth.py`](../../backend/src/api/auth.py)

---

## 1. Overview

ClimateGuard AI supports both modern asymmetric Supabase JWT signing keys (**ES256** and **RS256** via JWKS discovery) and legacy symmetric **HS256** verification (for explicitly configured environments). All cryptographic verification is delegated to `PyJWT` (`2.15.1`) + `cryptography` (`51.0.1`) or Python's `hmac.compare_digest` — no cryptographic primitives are implemented manually.

---

## 2. Signing Strategy Selection & Anti-Downgrade Guarantees

`load_auth_config()` resolves `signing_strategy` from environment variables without ever silently downgrading from asymmetric JWKS to HS256:

| Environment Variable | Purpose | Default / Behavior |
|---|---|---|
| `CG_JWT_SIGNING_STRATEGY` | Explicit strategy (`jwks` or `hs256`) | Optional. When set to `jwks`, HS256 is disabled even if `SUPABASE_JWT_SECRET` is set. Invalid values fail closed (`HTTP 503`). |
| `CG_JWT_JWKS_URL` | Explicit JWKS discovery URL | Defaults to `${SUPABASE_URL}/auth/v1/.well-known/jwks.json` when `SUPABASE_URL` is set. Setting `CG_JWT_JWKS_URL` selects `jwks` strategy automatically. |
| `CG_JWT_ALLOWED_ALGS` | Comma-separated asymmetric allowlist | Defaults to `ES256,RS256` (strictly intersected with `{"ES256", "RS256"}`). |
| `CG_JWT_ISSUER` | Expected `iss` claim | Defaults to `${SUPABASE_URL}/auth/v1`. Required in `CG_ENV=production` (`HTTP 503` if missing). |
| `CG_JWT_AUDIENCE` | Expected `aud` claim | Defaults to `authenticated` when Supabase/JWKS config is present. |
| `SUPABASE_JWT_SECRET` / `CG_JWT_SECRET` | HS256 shared secret | Used only when `signing_strategy == "hs256"`. |
| `CG_JWKS_CACHE_TTL_SECONDS` | JWKS cache lifetime | `300` seconds (minimum `5`). |
| `CG_JWKS_REFRESH_COOLDOWN_SECONDS` | Cooldown between unknown-`kid` refreshes | `30` seconds (minimum `1`). |
| `CG_JWKS_MAX_KEYS` | Max keys retained per JWKS bucket | `32` keys. |
| `CG_JWKS_TIMEOUT_SECONDS` | HTTP timeout for JWKS fetch | `5.0` seconds (minimum `0.5`). |
| `CG_JWT_ALLOW_HTTP_JWKS` | Localhost HTTP JWKS toggle (non-prod only) | Ignored in `CG_ENV=production`, which strictly requires `https://`. |

---

## 3. Verification & Fail-Closed Guarantees

1. **Algorithm Allowlisting:** The JWKS path accepts only `ES256` (EC P-256) and `RS256` (RSA-2048+ SHA-256). Tokens claiming `alg: HS256`, `alg: none`, or any unlisted algorithm are rejected (`HTTP 401`).
2. **`kid` & Key Usage Matching:** Tokens on the JWKS path must include a valid `kid` header matching an active `use="sig"` key in the JWKS payload, and the JWK's `alg` (if specified) must match the token header `alg`.
3. **Claims Validation:** Enforces `exp` (expired rejected), optional `nbf` (future rejected), `iat` type, `iss`, `aud`, `sub` format, and `typ` (`JWT` or omitted; e.g. `at+jwt` rejected).
4. **HTTPS & Redirect Protection:** Production (`CG_ENV=production`) requires `https://` JWKS URLs (`http://` fails closed with `HTTP 503`). Retrieval uses `httpx.Client(..., follow_redirects=False)`.
5. **Bounded Cache & Rotation:** `JWKSCache` bounds both cached URLs (`max_urls=8`) and keys per URL (`max_keys=32`), clears stale keys upon TTL expiration, refreshes on unknown `kid` only after `refresh_cooldown_seconds`, and raises `JWKSFetchError` (`HTTP 503`) on network errors or malformed JWKS payloads.
6. **Production `X-User-Id` Rejection:** In `CG_ENV=production`, `X-User-Id` is rejected with `HTTP 403`, and missing `Authorization` returns `HTTP 401`.

---

## 4. Operational Prerequisite Notice

This implementation has been verified against real local cryptographic `ES256`/`RS256` key pairs and a controlled local JWKS server. Live hosted Supabase Auth integration remains **`NOT_TESTED`** until connected to an authorized Supabase project (`SUPABASE_URL`, `CG_JWT_ISSUER`).
