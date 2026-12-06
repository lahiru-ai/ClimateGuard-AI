"""Real cryptographic JWKS (ES256 & RS256), caching, key rotation, and endpoint integration tests."""

from __future__ import annotations

import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import hmac
import json
import os
from pathlib import Path
import threading
import time
from typing import Any, Dict, Tuple
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi.testclient import TestClient
import jwt
from jwt.algorithms import ECAlgorithm, RSAAlgorithm

from backend.src.api.auth import (
    JWKSCache,
    JWKSFetchError,
    _DEFAULT_JWKS_CACHE,
    verify_hs256_jwt,
    verify_jwks_jwt,
)
from backend.src.api.main import app
from backend.src.notifications.repository import SQLiteNotificationRepository
from backend.src.notifications.service import NotificationService


def _gen_es256_pair(kid: str) -> Tuple[Any, Dict[str, Any]]:
    priv = ec.generate_private_key(ec.SECP256R1())
    jwk = json.loads(ECAlgorithm.to_jwk(priv.public_key()))
    jwk.update({"kid": kid, "alg": "ES256", "use": "sig"})
    return priv, jwk


def _gen_rs256_pair(kid: str) -> Tuple[Any, Dict[str, Any]]:
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(RSAAlgorithm.to_jwk(priv.public_key()))
    jwk.update({"kid": kid, "alg": "RS256", "use": "sig"})
    return priv, jwk


def _sign_asymmetric(
    payload: Dict[str, Any],
    private_key: Any,
    alg: str,
    kid: str,
    typ: str = "JWT",
) -> str:
    return jwt.encode(payload, private_key, algorithm=alg, headers={"kid": kid, "typ": typ})


def _make_hs256_jwt(payload: Dict[str, Any], secret: str) -> str:
    def _b64(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

    h = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    p = _b64(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(secret.encode("utf-8"), f"{h}.{p}".encode("ascii"), hashlib.sha256).digest()
    return f"{h}.{p}.{_b64(sig)}"


class _LocalJWKSServer:
    """Controlled local HTTP JWKS server for real end-to-end cryptographic tests."""

    def __init__(self, initial_keys: list[Dict[str, Any]]):
        self.keys = list(initial_keys)
        self.status_code = 200
        self.raw_body: str | None = None
        self.request_count = 0
        parent = self

        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                parent.request_count += 1
                self.send_response(parent.status_code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                body = (
                    parent.raw_body
                    if parent.raw_body is not None
                    else json.dumps({"keys": parent.keys})
                )
                self.wfile.write(body.encode("utf-8"))

            def log_message(self, format, *args):  # noqa: A002
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    @property
    def url(self) -> str:
        host, port = self._server.server_address
        return f"http://{host}:{port}/auth/v1/.well-known/jwks.json"

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()


def test_es256_and_rs256_valid_and_invalid_signatures():
    es_priv, es_jwk = _gen_es256_pair("es-kid-1")
    es_other, _ = _gen_es256_pair("es-kid-1")
    rs_priv, rs_jwk = _gen_rs256_pair("rs-kid-1")
    rs_other, _ = _gen_rs256_pair("rs-kid-1")

    server = _LocalJWKSServer([es_jwk, rs_jwk])
    cache = JWKSCache()
    now = int(time.time())
    iss = "https://example.supabase.co/auth/v1"
    aud = "authenticated"
    claims = {"sub": "user-es-1", "iss": iss, "aud": aud, "exp": now + 300, "iat": now}

    try:
        es_tok = _sign_asymmetric(claims, es_priv, "ES256", "es-kid-1")
        verified_es = verify_jwks_jwt(
            es_tok, server.url, expected_issuer=iss, expected_audience=aud, jwks_cache=cache, allow_http=True, now_epoch=now
        )
        assert verified_es["sub"] == "user-es-1"

        rs_claims = {**claims, "sub": "user-rs-1"}
        rs_tok = _sign_asymmetric(rs_claims, rs_priv, "RS256", "rs-kid-1")
        verified_rs = verify_jwks_jwt(
            rs_tok, server.url, expected_issuer=iss, expected_audience=aud, jwks_cache=cache, allow_http=True, now_epoch=now
        )
        assert verified_rs["sub"] == "user-rs-1"

        # Invalid signatures (signed with wrong private keys)
        bad_es = _sign_asymmetric(claims, es_other, "ES256", "es-kid-1")
        bad_rs = _sign_asymmetric(rs_claims, rs_other, "RS256", "rs-kid-1")
        for bad in (bad_es, bad_rs):
            try:
                verify_jwks_jwt(
                    bad, server.url, expected_issuer=iss, expected_audience=aud, jwks_cache=cache, allow_http=True, now_epoch=now
                )
                raise AssertionError("Expected invalid signature rejection")
            except ValueError:
                pass
    finally:
        server.close()


def test_jwks_claims_validation_and_algorithm_substitution():
    es_priv, es_jwk = _gen_es256_pair("es-kid-claims")
    server = _LocalJWKSServer([es_jwk])
    cache = JWKSCache()
    now = int(time.time())
    iss = "https://proj.supabase.co/auth/v1"
    aud = "authenticated"
    base = {"sub": "user-claims", "iss": iss, "aud": aud, "exp": now + 300}

    try:
        # Expired
        expired = _sign_asymmetric({**base, "exp": now - 10}, es_priv, "ES256", "es-kid-claims")
        # Not yet valid
        future_nbf = _sign_asymmetric({**base, "nbf": now + 60}, es_priv, "ES256", "es-kid-claims")
        # Wrong issuer
        wrong_iss = _sign_asymmetric({**base, "iss": "https://evil.invalid/auth/v1"}, es_priv, "ES256", "es-kid-claims")
        # Wrong audience
        wrong_aud = _sign_asymmetric({**base, "aud": "anon"}, es_priv, "ES256", "es-kid-claims")
        # Bad typ
        bad_typ = _sign_asymmetric(base, es_priv, "ES256", "es-kid-claims", typ="at+jwt")
        # Algorithm substitution: HS256 token presented to JWKS verifier
        hs_sub = _make_hs256_jwt(base, "some-secret")
        # alg=none
        none_tok = jwt.encode(base, None, algorithm="none", headers={"kid": "es-kid-claims"})

        for tok in (expired, future_nbf, wrong_iss, wrong_aud, bad_typ, hs_sub, none_tok):
            try:
                verify_jwks_jwt(
                    tok, server.url, expected_issuer=iss, expected_audience=aud, jwks_cache=cache, allow_http=True, now_epoch=now
                )
                raise AssertionError(f"Token unexpectedly accepted: {tok[:24]}")
            except ValueError:
                pass

        # Disallowed alg via allowlist (only RS256 allowed -> ES256 rejected)
        valid_es = _sign_asymmetric(base, es_priv, "ES256", "es-kid-claims")
        try:
            verify_jwks_jwt(
                valid_es,
                server.url,
                allowed_algorithms=frozenset({"RS256"}),
                expected_issuer=iss,
                expected_audience=aud,
                jwks_cache=cache,
                allow_http=True,
                now_epoch=now,
            )
            raise AssertionError("ES256 should be rejected when allowlist is RS256 only")
        except ValueError:
            pass
    finally:
        server.close()


def test_jwks_caching_cooldown_ttl_and_key_rotation():
    priv1, jwk1 = _gen_es256_pair("kid-v1")
    priv2, jwk2 = _gen_es256_pair("kid-v2")
    server = _LocalJWKSServer([jwk1])

    clock_now = [1000.0]
    cache = JWKSCache(clock=lambda: clock_now[0])
    now = int(time.time())
    iss = "https://rot.supabase.co/auth/v1"
    aud = "authenticated"
    claims = {"sub": "user-rot", "iss": iss, "aud": aud, "exp": now + 600}

    try:
        tok1 = _sign_asymmetric(claims, priv1, "ES256", "kid-v1")
        tok2 = _sign_asymmetric(claims, priv2, "ES256", "kid-v2")
        tok_unknown = _sign_asymmetric(claims, priv1, "ES256", "kid-unknown")

        # 1st call fetches JWKS once; 2nd call hits cache (request_count remains 1)
        assert verify_jwks_jwt(tok1, server.url, expected_issuer=iss, expected_audience=aud, jwks_cache=cache, allow_http=True, now_epoch=now)["sub"] == "user-rot"
        assert verify_jwks_jwt(tok1, server.url, expected_issuer=iss, expected_audience=aud, jwks_cache=cache, allow_http=True, now_epoch=now)["sub"] == "user-rot"
        assert server.request_count == 1

        # Unknown kid within cooldown (t=1005 < 1000+30) must NOT trigger a JWKS fetch
        clock_now[0] = 1005.0
        try:
            verify_jwks_jwt(tok_unknown, server.url, expected_issuer=iss, expected_audience=aud, jwks_cache=cache, refresh_cooldown_seconds=30, allow_http=True, now_epoch=now)
            raise AssertionError("Unknown kid should fail")
        except ValueError:
            pass
        assert server.request_count == 1

        # Rotate server to kid-v2 only; once cooldown passes (t=1035), unknown kid-v2 refreshes & succeeds
        server.keys = [jwk2]
        clock_now[0] = 1035.0
        assert verify_jwks_jwt(tok2, server.url, expected_issuer=iss, expected_audience=aud, jwks_cache=cache, ttl_seconds=300, refresh_cooldown_seconds=30, allow_http=True, now_epoch=now)["sub"] == "user-rot"
        assert server.request_count == 2

        # Old kid-v1 was rotated out on refresh and must now be rejected
        try:
            verify_jwks_jwt(tok1, server.url, expected_issuer=iss, expected_audience=aud, jwks_cache=cache, ttl_seconds=300, refresh_cooldown_seconds=30, allow_http=True, now_epoch=now)
            raise AssertionError("Rotated-out kid-v1 must be rejected")
        except ValueError:
            pass

        # Advance past TTL (t=1400 >= 1035+300) -> cache expires and re-fetches
        clock_now[0] = 1400.0
        assert verify_jwks_jwt(tok2, server.url, expected_issuer=iss, expected_audience=aud, jwks_cache=cache, ttl_seconds=300, refresh_cooldown_seconds=30, allow_http=True, now_epoch=now)["sub"] == "user-rot"
        assert server.request_count == 3
    finally:
        server.close()


def test_jwks_malformed_responses_and_network_failures():
    es_priv, es_jwk = _gen_es256_pair("kid-err")
    server = _LocalJWKSServer([es_jwk])
    now = int(time.time())
    tok = _sign_asymmetric({"sub": "u1", "iss": "i", "aud": "a", "exp": now + 60}, es_priv, "ES256", "kid-err")

    try:
        # Invalid JSON
        server.raw_body = "{not-json"
        try:
            verify_jwks_jwt(tok, server.url, expected_issuer="i", expected_audience="a", jwks_cache=JWKSCache(), allow_http=True, now_epoch=now)
            raise AssertionError("Malformed JSON should raise JWKSFetchError")
        except JWKSFetchError:
            pass

        # Missing 'keys' array
        server.raw_body = '{"unexpected": []}'
        try:
            verify_jwks_jwt(tok, server.url, expected_issuer="i", expected_audience="a", jwks_cache=JWKSCache(), allow_http=True, now_epoch=now)
            raise AssertionError("Missing keys should raise JWKSFetchError")
        except JWKSFetchError:
            pass

        # HTTP 500
        server.raw_body = None
        server.status_code = 500
        try:
            verify_jwks_jwt(tok, server.url, expected_issuer="i", expected_audience="a", jwks_cache=JWKSCache(), allow_http=True, now_epoch=now)
            raise AssertionError("HTTP 500 should raise JWKSFetchError")
        except JWKSFetchError:
            pass
    finally:
        server.close()

    # Closed port -> network failure -> JWKSFetchError
    try:
        verify_jwks_jwt(tok, server.url, expected_issuer="i", expected_audience="a", jwks_cache=JWKSCache(), timeout_seconds=0.5, allow_http=True, now_epoch=now)
        raise AssertionError("Unreachable JWKS server should raise JWKSFetchError")
    except JWKSFetchError:
        pass


def test_notification_endpoints_jwks_and_hs256_integration(tmp_path: Path):
    es_priv, es_jwk = _gen_es256_pair("api-es-1")
    rs_priv, rs_jwk = _gen_rs256_pair("api-rs-1")
    server = _LocalJWKSServer([es_jwk, rs_jwk])
    _DEFAULT_JWKS_CACHE.clear()

    iss = "https://cg-test.supabase.co/auth/v1"
    aud = "authenticated"
    now = int(time.time())
    tok_alice = _sign_asymmetric({"sub": "alice-es", "iss": iss, "aud": aud, "exp": now + 300}, es_priv, "ES256", "api-es-1")
    tok_bob = _sign_asymmetric({"sub": "bob-rs", "iss": iss, "aud": aud, "exp": now + 300}, rs_priv, "RS256", "api-rs-1")
    tok_expired = _sign_asymmetric({"sub": "alice-es", "iss": iss, "aud": aud, "exp": now - 10}, es_priv, "ES256", "api-es-1")
    hs_secret = "explicit-hs256-test-secret-0123456789"
    tok_hs = _make_hs256_jwt({"sub": "alice-es", "iss": iss, "aud": aud, "exp": now + 300}, hs_secret)

    svc = NotificationService(repository=SQLiteNotificationRepository(db_path=tmp_path / "jwks_api.db"))

    try:
        with patch("backend.src.api.v1.notifications_routes._notification_service", svc):
            with patch.dict(
                os.environ,
                {
                    "CG_ENV": "development",
                    "CG_JWT_SIGNING_STRATEGY": "jwks",
                    "CG_JWT_JWKS_URL": server.url,
                    "CG_JWT_ISSUER": iss,
                    "CG_JWT_AUDIENCE": aud,
                    "CG_JWT_ALLOW_HTTP_JWKS": "true",
                    "SUPABASE_JWT_SECRET": hs_secret,
                },
                clear=False,
            ):
                client = TestClient(app)
                # ES256 Alice creates subscription & updates prefs
                r_put = client.put(
                    "/api/v1/notification-preferences",
                    headers={"Authorization": f"Bearer {tok_alice}"},
                    json={"districts": ["Colombo"], "preferred_language": "si"},
                )
                assert r_put.status_code == 200
                assert r_put.json()["user_id"] == "alice-es"

                r_sub = client.post(
                    "/api/v1/notification-subscriptions",
                    headers={"Authorization": f"Bearer {tok_alice}"},
                    json={"channel": "in_app", "hazard_types": ["flood"], "districts": ["Colombo"]},
                )
                assert r_sub.status_code == 201
                sub_id = r_sub.json()["subscription_id"]

                # RS256 Bob cannot see or delete Alice's subscription
                r_bob_list = client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {tok_bob}"})
                assert r_bob_list.status_code == 200
                assert r_bob_list.json()["user_id"] == "bob-rs"

                r_bob_del = client.delete(
                    f"/api/v1/notification-subscriptions/{sub_id}",
                    headers={"Authorization": f"Bearer {tok_bob}"},
                )
                assert r_bob_del.status_code == 404

                # Expired & invalid tokens -> 401
                assert client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {tok_expired}"}).status_code == 401
                assert client.get("/api/v1/notifications", headers={"Authorization": "Bearer not.a.jwt"}).status_code == 401

                # No downgrade: HS256 token must be rejected when strategy is JWKS
                assert client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {tok_hs}"}).status_code == 401

            # Production fail-closed: HTTP JWKS URL rejected with 503, missing token -> 401, X-User-Id -> 403
            with patch.dict(
                os.environ,
                {
                    "CG_ENV": "production",
                    "CG_JWT_SIGNING_STRATEGY": "jwks",
                    "CG_JWT_JWKS_URL": server.url,
                    "CG_JWT_ISSUER": iss,
                    "CG_JWT_AUDIENCE": aud,
                },
                clear=False,
            ):
                prod_client = TestClient(app)
                assert prod_client.get("/api/v1/notifications").status_code == 401
                assert prod_client.get("/api/v1/notifications", headers={"X-User-Id": "alice-es"}).status_code == 403
                assert prod_client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {tok_alice}"}).status_code == 503

            # Explicit HS256 compatibility in permitted environment
            with patch.dict(
                os.environ,
                {
                    "CG_ENV": "production",
                    "CG_JWT_SIGNING_STRATEGY": "hs256",
                    "SUPABASE_JWT_SECRET": hs_secret,
                    "CG_JWT_ISSUER": iss,
                    "CG_JWT_AUDIENCE": aud,
                    "CG_JWT_JWKS_URL": "",
                },
                clear=False,
            ):
                hs_client = TestClient(app)
                r_hs = hs_client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {tok_hs}"})
                assert r_hs.status_code == 200
                assert r_hs.json()["user_id"] == "alice-es"
    finally:
        server.close()
        _DEFAULT_JWKS_CACHE.clear()
