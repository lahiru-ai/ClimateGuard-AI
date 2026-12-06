"""Production-compatible JWT authentication & authorization for ClimateGuard AI.

Supports:
- Supabase-compatible asymmetric JWT verification via JWKS (ES256 & RS256) using PyJWT + cryptography,
  with bounded JWKS caching, unknown-kid refresh cooldown, and safe key rotation.
- Strict RFC 7519 HS256 JWT verification (for explicitly configured HS256 environments) using
  constant-time hmac.compare_digest.
- Separate verification paths with zero algorithm confusion and zero automatic downgrade from
  asymmetric JWKS verification to HS256.
- Never trusts client-supplied X-User-Id in production or when Bearer JWT is supplied.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import hmac
import json
import os
import re
import threading
import time
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Tuple
from urllib.parse import urlparse

from fastapi import Header, HTTPException
import httpx
import jwt
from jwt.algorithms import ECAlgorithm, RSAAlgorithm

from backend.src.api.config import load_local_env

_DEV_USER_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_JWT_SUB_RE = re.compile(r"^[A-Za-z0-9_.:@-]{1,128}$")
_KID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
_SUPPORTED_ASYMMETRIC_ALGS: FrozenSet[str] = frozenset({"ES256", "RS256"})


class JWKSFetchError(RuntimeError):
    """Raised when JWKS retrieval or parsing fails and verification cannot proceed."""


@dataclass(frozen=True)
class AuthConfig:
    environment: str
    signing_strategy: str  # "jwks" | "hs256" | "" | invalid value
    jwt_secret: str
    jwks_url: Optional[str]
    allowed_asymmetric_algs: FrozenSet[str]
    expected_issuer: Optional[str]
    expected_audience: Optional[str]
    jwks_cache_ttl_seconds: int = 300
    jwks_refresh_cooldown_seconds: int = 30
    jwks_max_keys: int = 32
    jwks_timeout_seconds: float = 5.0
    allow_http_jwks: bool = False


def _parse_positive_int(raw: Optional[str], default: int, minimum: int = 1) -> int:
    if not raw:
        return default
    try:
        return max(minimum, int(raw.strip()))
    except ValueError:
        return default


def _parse_allowed_asymmetric_algs(raw: Optional[str]) -> FrozenSet[str]:
    if not raw or not raw.strip():
        return _SUPPORTED_ASYMMETRIC_ALGS
    parsed = frozenset(a.strip().upper() for a in raw.split(",") if a.strip())
    return parsed & _SUPPORTED_ASYMMETRIC_ALGS


def load_auth_config() -> AuthConfig:
    """Load JWT verification settings from environment (never hardcodes secrets)."""
    load_local_env()
    env = os.getenv("CG_ENV", "development").strip().lower()
    jwt_secret = (
        os.getenv("SUPABASE_JWT_SECRET", "").strip()
        or os.getenv("CG_JWT_SECRET", "").strip()
    )
    supabase_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    explicit_jwks_url = os.getenv("CG_JWT_JWKS_URL", "").strip()
    jwks_url: Optional[str] = explicit_jwks_url or (
        f"{supabase_url}/auth/v1/.well-known/jwks.json" if supabase_url else None
    )

    explicit_strategy = os.getenv("CG_JWT_SIGNING_STRATEGY", "").strip().lower()
    if explicit_strategy:
        strategy = explicit_strategy
    elif explicit_jwks_url:
        # Never downgrade from explicit JWKS to HS256 even if a secret is also present.
        strategy = "jwks"
    elif supabase_url and not jwt_secret:
        strategy = "jwks"
    elif jwt_secret:
        strategy = "hs256"
    else:
        strategy = ""

    expected_iss = os.getenv("CG_JWT_ISSUER", "").strip() or (
        f"{supabase_url}/auth/v1" if supabase_url else None
    )
    expected_aud = os.getenv("CG_JWT_AUDIENCE", "").strip() or (
        "authenticated" if (supabase_url or os.getenv("SUPABASE_JWT_SECRET", "").strip() or explicit_jwks_url) else None
    )
    allow_http_jwks = env != "production" and os.getenv("CG_JWT_ALLOW_HTTP_JWKS", "true").strip().lower() in (
        "1", "true", "yes"
    )
    try:
        timeout_sec = max(0.5, float(os.getenv("CG_JWKS_TIMEOUT_SECONDS", "5.0").strip()))
    except ValueError:
        timeout_sec = 5.0

    return AuthConfig(
        environment=env,
        signing_strategy=strategy,
        jwt_secret=jwt_secret,
        jwks_url=jwks_url,
        allowed_asymmetric_algs=_parse_allowed_asymmetric_algs(os.getenv("CG_JWT_ALLOWED_ALGS")),
        expected_issuer=expected_iss,
        expected_audience=expected_aud,
        jwks_cache_ttl_seconds=_parse_positive_int(os.getenv("CG_JWKS_CACHE_TTL_SECONDS"), 300, minimum=5),
        jwks_refresh_cooldown_seconds=_parse_positive_int(
            os.getenv("CG_JWKS_REFRESH_COOLDOWN_SECONDS"), 30, minimum=1
        ),
        jwks_max_keys=_parse_positive_int(os.getenv("CG_JWKS_MAX_KEYS"), 32, minimum=1),
        jwks_timeout_seconds=timeout_sec,
        allow_http_jwks=allow_http_jwks,
    )


def _b64url_decode(segment: str) -> bytes:
    if not segment or not re.fullmatch(r"[A-Za-z0-9_-]+", segment):
        raise ValueError("Invalid base64url segment.")
    padded = segment + "=" * ((4 - len(segment) % 4) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii"))


def _validate_claims(
    payload: Dict[str, Any],
    expected_issuer: Optional[str],
    expected_audience: Optional[str],
    now: int,
) -> Dict[str, Any]:
    """Validate standard RFC 7519 claims (exp, nbf, iat, iss, aud, sub)."""
    exp = payload.get("exp")
    if not isinstance(exp, (int, float)) or isinstance(exp, bool):
        raise ValueError("JWT missing valid 'exp' claim.")
    if now >= int(exp):
        raise ValueError("JWT token has expired.")

    nbf = payload.get("nbf")
    if nbf is not None:
        if not isinstance(nbf, (int, float)) or isinstance(nbf, bool):
            raise ValueError("Invalid JWT 'nbf' claim.")
        if now < int(nbf):
            raise ValueError("JWT token is not yet valid.")

    iat = payload.get("iat")
    if iat is not None and (not isinstance(iat, (int, float)) or isinstance(iat, bool)):
        raise ValueError("Invalid JWT 'iat' claim.")

    if expected_issuer:
        if payload.get("iss") != expected_issuer:
            raise ValueError("JWT issuer ('iss') mismatch.")

    if expected_audience:
        aud = payload.get("aud")
        if isinstance(aud, list):
            aud_ok = expected_audience in aud
        else:
            aud_ok = aud == expected_audience
        if not aud_ok:
            raise ValueError("JWT audience ('aud') mismatch.")

    sub = payload.get("sub")
    if not isinstance(sub, str) or not _JWT_SUB_RE.match(sub):
        raise ValueError("JWT missing valid 'sub' claim.")

    return payload


def _parse_unverified_header(token: str) -> Tuple[Dict[str, Any], str, str, str]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed JWT: expected 3 segments.")
    h_b64, p_b64, s_b64 = parts
    try:
        header = json.loads(_b64url_decode(h_b64).decode("utf-8"))
    except Exception as exc:
        raise ValueError("Malformed JWT header encoding.") from exc
    if not isinstance(header, dict):
        raise ValueError("Malformed JWT header JSON structure.")
    typ = header.get("typ")
    if typ is not None and (not isinstance(typ, str) or typ.upper() != "JWT"):
        raise ValueError(f"Invalid JWT 'typ' header: {typ!r}.")
    return header, h_b64, p_b64, s_b64


def verify_hs256_jwt(
    token: str,
    secret: str,
    expected_issuer: Optional[str] = None,
    expected_audience: Optional[str] = None,
    now_epoch: Optional[int] = None,
) -> Dict[str, Any]:
    """Verify an HS256 JWT signature and standard claims; raise ValueError on any failure."""
    if not secret:
        raise ValueError("JWT verification secret is not configured.")
    header, h_b64, p_b64, s_b64 = _parse_unverified_header(token)

    try:
        payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
        sig_bytes = _b64url_decode(s_b64)
    except Exception as exc:
        raise ValueError("Malformed JWT encoding.") from exc

    if not isinstance(payload, dict):
        raise ValueError("Malformed JWT JSON structure.")

    alg = header.get("alg")
    if alg != "HS256":
        raise ValueError(f"Unsupported or disallowed JWT algorithm: {alg!r}.")

    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(sig_bytes, expected_sig):
        raise ValueError("Invalid JWT signature.")

    now = int(now_epoch if now_epoch is not None else time.time())
    return _validate_claims(payload, expected_issuer, expected_audience, now)


@dataclass(frozen=True)
class _CachedJWKEntry:
    kid: str
    alg: str
    public_key: Any


@dataclass
class _JWKSUrlCacheBucket:
    keys: Dict[str, _CachedJWKEntry]
    fetched_at: float
    last_refresh_attempt_at: float


def _validate_jwks_url(jwks_url: str, allow_http: bool) -> None:
    parsed = urlparse(jwks_url)
    if parsed.scheme == "https" and parsed.netloc:
        return
    if allow_http and parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "localhost", "::1"):
        return
    raise JWKSFetchError(
        "JWKS URL must use HTTPS (localhost HTTP is permitted only in non-production environments)."
    )


def _fetch_jwks_http(jwks_url: str, timeout_seconds: float) -> Dict[str, Any]:
    try:
        with httpx.Client(timeout=timeout_seconds, follow_redirects=False) as client:
            resp = client.get(jwks_url, headers={"Accept": "application/json"})
    except Exception as exc:
        raise JWKSFetchError(f"Failed to retrieve JWKS: {exc.__class__.__name__}") from exc
    if resp.status_code != 200:
        raise JWKSFetchError(f"JWKS endpoint returned HTTP {resp.status_code}.")
    try:
        data = resp.json()
    except Exception as exc:
        raise JWKSFetchError("JWKS endpoint returned invalid JSON.") from exc
    if not isinstance(data, dict):
        raise JWKSFetchError("Malformed JWKS payload: expected JSON object.")
    return data


def _jwk_to_entry(jwk: Dict[str, Any]) -> Optional[_CachedJWKEntry]:
    if not isinstance(jwk, dict):
        return None
    kid = jwk.get("kid")
    if not isinstance(kid, str) or not _KID_RE.match(kid):
        return None
    use = jwk.get("use")
    if use is not None and use != "sig":
        return None
    kty = jwk.get("kty")
    jwk_alg = jwk.get("alg")
    try:
        if kty == "EC":
            alg = jwk_alg or "ES256"
            if alg != "ES256" or jwk.get("crv") != "P-256":
                return None
            key = ECAlgorithm.from_jwk(json.dumps(jwk))
            return _CachedJWKEntry(kid=kid, alg="ES256", public_key=key)
        if kty == "RSA":
            alg = jwk_alg or "RS256"
            if alg != "RS256":
                return None
            key = RSAAlgorithm.from_jwk(json.dumps(jwk))
            return _CachedJWKEntry(kid=kid, alg="RS256", public_key=key)
    except Exception:
        return None
    return None


class JWKSCache:
    """Thread-safe bounded JWKS cache with TTL expiry and unknown-kid refresh cooldown."""

    def __init__(
        self,
        fetcher: Optional[Callable[[str, float], Dict[str, Any]]] = None,
        clock: Callable[[], float] = time.monotonic,
        max_urls: int = 8,
    ):
        self._fetcher = fetcher or _fetch_jwks_http
        self._clock = clock
        self._max_urls = max(1, max_urls)
        self._lock = threading.Lock()
        self._buckets: Dict[str, _JWKSUrlCacheBucket] = {}

    def clear(self) -> None:
        with self._lock:
            self._buckets.clear()

    def _parse_jwks_entries(self, payload: Dict[str, Any], max_keys: int) -> Dict[str, _CachedJWKEntry]:
        raw_keys = payload.get("keys")
        if not isinstance(raw_keys, list):
            raise JWKSFetchError("Malformed JWKS payload: missing 'keys' array.")
        entries: Dict[str, _CachedJWKEntry] = {}
        for raw_jwk in raw_keys[:max_keys]:
            entry = _jwk_to_entry(raw_jwk)
            if entry is not None:
                entries[entry.kid] = entry
        return entries

    def get_key(
        self,
        jwks_url: str,
        kid: str,
        *,
        ttl_seconds: int = 300,
        refresh_cooldown_seconds: int = 30,
        max_keys: int = 32,
        timeout_seconds: float = 5.0,
        allow_http: bool = False,
    ) -> Optional[_CachedJWKEntry]:
        _validate_jwks_url(jwks_url, allow_http=allow_http)
        now = self._clock()

        with self._lock:
            bucket = self._buckets.get(jwks_url)
            if bucket is not None:
                is_expired = (now - bucket.fetched_at) >= ttl_seconds
                if not is_expired:
                    cached = bucket.keys.get(kid)
                    if cached is not None:
                        return cached
                    # Unknown kid on non-expired cache: enforce refresh cooldown.
                    if (now - bucket.last_refresh_attempt_at) < refresh_cooldown_seconds:
                        return None
                else:
                    # Cache expired: drop stale keys so they are never trusted indefinitely.
                    bucket.keys = {}

            if bucket is None:
                if len(self._buckets) >= self._max_urls:
                    oldest_url = min(self._buckets, key=lambda u: self._buckets[u].fetched_at)
                    del self._buckets[oldest_url]
                bucket = _JWKSUrlCacheBucket(keys={}, fetched_at=0.0, last_refresh_attempt_at=0.0)
                self._buckets[jwks_url] = bucket

            bucket.last_refresh_attempt_at = now

        # Perform network I/O outside lock, then update bucket atomically.
        payload = self._fetcher(jwks_url, timeout_seconds)
        parsed_keys = self._parse_jwks_entries(payload, max_keys=max_keys)

        with self._lock:
            bucket = self._buckets.get(jwks_url)
            if bucket is None:
                bucket = _JWKSUrlCacheBucket(keys=parsed_keys, fetched_at=now, last_refresh_attempt_at=now)
                self._buckets[jwks_url] = bucket
            else:
                bucket.keys = parsed_keys
                bucket.fetched_at = now
                bucket.last_refresh_attempt_at = now
            return bucket.keys.get(kid)


_DEFAULT_JWKS_CACHE = JWKSCache()


def verify_jwks_jwt(
    token: str,
    jwks_url: str,
    *,
    allowed_algorithms: FrozenSet[str] = _SUPPORTED_ASYMMETRIC_ALGS,
    expected_issuer: Optional[str] = None,
    expected_audience: Optional[str] = None,
    jwks_cache: Optional[JWKSCache] = None,
    ttl_seconds: int = 300,
    refresh_cooldown_seconds: int = 30,
    max_keys: int = 32,
    timeout_seconds: float = 5.0,
    allow_http: bool = False,
    now_epoch: Optional[int] = None,
) -> Dict[str, Any]:
    """Verify an asymmetric ES256/RS256 JWT against a JWKS endpoint; raise ValueError or JWKSFetchError."""
    allowed = allowed_algorithms & _SUPPORTED_ASYMMETRIC_ALGS
    if not allowed:
        raise ValueError("No supported asymmetric JWT algorithms configured.")
    if not jwks_url:
        raise JWKSFetchError("JWKS URL is not configured.")

    header, _, _, _ = _parse_unverified_header(token)
    alg = header.get("alg")
    if not isinstance(alg, str) or alg not in allowed:
        raise ValueError(f"Unsupported or disallowed JWT algorithm: {alg!r}.")

    kid = header.get("kid")
    if not isinstance(kid, str) or not _KID_RE.match(kid):
        raise ValueError("JWT missing valid 'kid' header.")

    cache = jwks_cache or _DEFAULT_JWKS_CACHE
    entry = cache.get_key(
        jwks_url,
        kid,
        ttl_seconds=ttl_seconds,
        refresh_cooldown_seconds=refresh_cooldown_seconds,
        max_keys=max_keys,
        timeout_seconds=timeout_seconds,
        allow_http=allow_http,
    )
    if entry is None:
        raise ValueError(f"Unknown signing key 'kid': {kid!r}.")
    if entry.alg != alg:
        raise ValueError(f"JWK algorithm mismatch: expected {entry.alg!r}, got {alg!r}.")

    try:
        payload = jwt.decode(
            token,
            key=entry.public_key,
            algorithms=[entry.alg],
            options={
                "verify_signature": True,
                "verify_exp": False,
                "verify_nbf": False,
                "verify_iat": False,
                "verify_iss": False,
                "verify_aud": False,
            },
        )
    except jwt.PyJWTError as exc:
        raise ValueError(f"Invalid JWT signature or structure: {exc}") from exc

    if not isinstance(payload, dict):
        raise ValueError("Malformed JWT JSON structure.")

    now = int(now_epoch if now_epoch is not None else time.time())
    return _validate_claims(payload, expected_issuer, expected_audience, now)


async def get_authenticated_user(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
) -> str:
    """
    Authenticate caller and return canonical user_id.
    - Production (CG_ENV=production): strictly requires valid Bearer JWT; rejects X-User-Id (403).
    - Development: verifies Bearer JWT if provided; otherwise permits X-User-Id dev header.
    """
    cfg = load_auth_config()
    is_prod = cfg.environment == "production"

    if authorization is not None and authorization.strip():
        parts = authorization.strip().split(None, 1)
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise HTTPException(
                status_code=401,
                detail="Invalid Authorization header format. Expected 'Bearer <token>'.",
            )
        token = parts[1].strip()

        if is_prod and not cfg.expected_issuer:
            raise HTTPException(
                status_code=503,
                detail="Authentication service unavailable: JWT issuer is not configured for production.",
            )

        if cfg.signing_strategy == "jwks":
            if not cfg.jwks_url or not cfg.allowed_asymmetric_algs:
                raise HTTPException(
                    status_code=503,
                    detail="Authentication service unavailable: JWKS URL or allowed algorithms not configured.",
                )
            try:
                claims = verify_jwks_jwt(
                    token=token,
                    jwks_url=cfg.jwks_url,
                    allowed_algorithms=cfg.allowed_asymmetric_algs,
                    expected_issuer=cfg.expected_issuer,
                    expected_audience=cfg.expected_audience,
                    ttl_seconds=cfg.jwks_cache_ttl_seconds,
                    refresh_cooldown_seconds=cfg.jwks_refresh_cooldown_seconds,
                    max_keys=cfg.jwks_max_keys,
                    timeout_seconds=cfg.jwks_timeout_seconds,
                    allow_http=cfg.allow_http_jwks,
                )
                return str(claims["sub"])
            except JWKSFetchError as exc:
                raise HTTPException(
                    status_code=503,
                    detail=f"Authentication service unavailable: {exc}",
                ) from exc
            except ValueError as exc:
                raise HTTPException(status_code=401, detail=f"Authentication failed: {exc}") from exc

        if cfg.signing_strategy == "hs256":
            if not cfg.jwt_secret:
                raise HTTPException(
                    status_code=503,
                    detail="Authentication service unavailable: JWT verification secret is not configured.",
                )
            try:
                claims = verify_hs256_jwt(
                    token=token,
                    secret=cfg.jwt_secret,
                    expected_issuer=cfg.expected_issuer,
                    expected_audience=cfg.expected_audience,
                )
                return str(claims["sub"])
            except ValueError as exc:
                raise HTTPException(status_code=401, detail=f"Authentication failed: {exc}") from exc

        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable: no valid JWT signing strategy is configured.",
        )

    if is_prod:
        if x_user_id is not None:
            raise HTTPException(
                status_code=403,
                detail=(
                    "Notification user data is restricted in production unless authenticated via Bearer JWT. "
                    "X-User-Id is a development-only demonstration header."
                ),
            )
        raise HTTPException(
            status_code=401,
            detail="Authentication required: supply a valid Authorization: Bearer <token> header.",
        )

    if not x_user_id or not _DEV_USER_ID_RE.match(x_user_id.strip()):
        raise HTTPException(
            status_code=401,
            detail="Authentication required: supply a Bearer JWT or valid development X-User-Id header.",
        )
    return x_user_id.strip()
