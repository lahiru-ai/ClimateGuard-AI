"""Comprehensive tests for Persistent Notification Storage & Production JWT Auth."""

from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import hashlib
import hmac
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.src.api.auth import verify_hs256_jwt
from backend.src.api.main import app
from backend.src.api.v1 import notifications_routes
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.notifications.repository import PostgresNotificationRepository, SQLiteNotificationRepository
from backend.src.notifications.service import NotificationService
from backend.src.services.warning_service import WarningService, WarningVerificationStatus


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _make_hs256_jwt(payload: dict, secret: str, header: dict | None = None) -> str:
    hdr = header or {"alg": "HS256", "typ": "JWT"}
    h_b64 = _b64u(json.dumps(hdr, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64u(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64u(sig)}"


class TestNotificationPersistenceAndAuth(unittest.TestCase):
    TEST_SECRET = "unit-test-only-hs256-secret-32-bytes"
    TEST_ISS = "https://example-project.supabase.co/auth/v1"
    TEST_AUD = "authenticated"

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db_path = Path(self.tmp_dir.name) / "notifications_test.db"
        self.repo = SQLiteNotificationRepository(db_path=self.db_path)
        self.svc = NotificationService(repository=self.repo)
        self.warn_svc = WarningService()
        self.now = datetime(2026, 12, 6, 18, 0, tzinfo=COLOMBO_TZ)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def _sample_warning(self, wid: str = "WARN-PERSIST-1", level: str | None = None):
        return self.warn_svc.validate_and_normalize(
            {
                "warning_id": wid,
                "issuing_authority": "Disaster Management Centre (DMC)",
                "hazard_type": "flood",
                "official_warning_title": "Test Persistent Bulletin",
                "warning_reference_number": f"DMC/{wid}",
                "warning_level": level,
                "affected_districts": ["Ratnapura"],
                "affected_dsds": ["Ratnapura"],
                "affected_river_basins": ["Kalu Ganga"],
                "geographic_scope_level": "basin",
                "issued_timestamp": (self.now - timedelta(hours=1)).isoformat(),
                "valid_from_timestamp": (self.now - timedelta(hours=1)).isoformat(),
                "valid_until_timestamp": None,
                "original_language": "en",
                "original_text": None,
                "original_bulletin_url": "https://www.dmc.gov.lk/",
                "publication_format": "PDF",
                "retrieval_timestamp": self.now.isoformat(),
                "verification_status": WarningVerificationStatus.VERIFIED_OFFICIAL_BULLETIN.value,
                "source_provenance": "TEST_FIXTURE",
                "is_sample_fixture": True,
            },
            reference_time=self.now,
        )

    def test_persistence_across_restart_and_null_preservation(self):
        """Preferences, subscriptions, inbox events, and read status survive repository/service restart."""
        self.svc.update_preferences(
            "user-persist", ["flood"], ["Ratnapura"], [], ["Kalu Ganga"], "si", ["in_app"], False
        )
        sub = self.svc.create_subscription("user-persist", "in_app", ["flood"], ["Ratnapura"], [], False)
        ev = self.svc.process_official_warning("user-persist", self._sample_warning(level=None))
        self.assertIsNotNone(ev)
        self.assertIsNone(ev.warning_level)
        self.assertIsNone(ev.valid_until_timestamp)

        # Simulate backend restart: fresh repo + service on same DB file
        svc_restarted = NotificationService(repository=SQLiteNotificationRepository(db_path=self.db_path))
        prefs2 = svc_restarted.get_preferences("user-persist")
        self.assertEqual(prefs2.preferred_language, "si")
        subs2 = svc_restarted.list_subscriptions("user-persist")
        self.assertEqual(len(subs2), 1)
        self.assertEqual(subs2[0].subscription_id, sub.subscription_id)

        inbox2 = svc_restarted.list_notifications("user-persist")
        self.assertEqual(len(inbox2), 1)
        self.assertIsNone(inbox2[0].warning_level)
        self.assertEqual(svc_restarted.get_unread_count("user-persist"), 1)

        # Mark read & verify survives another restart
        svc_restarted.mark_as_read("user-persist", ev.notification_id)
        svc_3 = NotificationService(repository=SQLiteNotificationRepository(db_path=self.db_path))
        self.assertEqual(svc_3.get_unread_count("user-persist"), 0)
        self.assertTrue(svc_3.list_notifications("user-persist")[0].read)
        self.assertIsNotNone(svc_3.list_notifications("user-persist")[0].read_at)

    def test_database_rollback_and_sql_injection_resistance(self):
        """Transaction errors roll back cleanly; SQL injection strings do not bypass isolation."""
        self.svc.update_preferences("alice", ["flood"], ["Ratnapura"], [], [], "en", ["in_app"], False)
        conn = sqlite3.connect(str(self.db_path))
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.execute("DELETE FROM notification_preferences WHERE user_id = ?", ("alice",))
                # Trigger CHECK constraint failure (invalid language 'xx')
                conn.execute(
                    "INSERT INTO notification_preferences VALUES ('bad','[]','[]','[]','[]','xx','[]',0,'now')"
                )
                conn.execute("COMMIT")
            except sqlite3.IntegrityError:
                conn.execute("ROLLBACK")
        finally:
            conn.close()

        # Alice's row survived rollback
        self.assertIsNotNone(self.repo.get_preferences("alice"))
        # SQLi query string returns empty list safely
        self.assertEqual(self.svc.list_notifications("' OR '1'='1"), [])

    def test_concurrent_updates_sqlite_wal(self):
        """Concurrent preference updates across threads succeed without SQLite lock corruption."""
        def _worker(i: int) -> str:
            uid = f"concurrent-user-{i % 4}"
            lang = ("en", "si", "ta")[i % 3]
            prefs = self.svc.update_preferences(uid, ["flood"], ["Ratnapura"], [], [], lang, ["in_app"], False)
            return prefs.preferred_language

        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(_worker, range(24)))
        self.assertEqual(len(results), 24)

    def test_concurrent_duplicate_warning_writes_idempotent(self):
        """Concurrent threads processing the same warning must insert once and return None for duplicates."""
        w = self._sample_warning("WARN-RACE-1")

        def _process(_idx: int):
            return self.svc.process_official_warning("race-user", w)

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(_process, range(8)))

        created = [o for o in outcomes if o is not None]
        self.assertEqual(len(created), 1)
        self.assertEqual(len(self.svc.list_notifications("race-user")), 1)

    def test_algorithm_substitution_bad_typ_and_missing_issuer_in_prod(self):
        """Reject ES256/RS256 substitution, bad typ, bad iat/sub, and unconfigured prod issuer."""
        now = int(time.time())
        base = {"sub": "user-1", "iss": self.TEST_ISS, "aud": self.TEST_AUD, "exp": now + 300}

        for alg in ("RS256", "ES256", "HS512"):
            tok = _make_hs256_jwt(base, self.TEST_SECRET, header={"alg": alg, "typ": "JWT"})
            with self.assertRaises(ValueError):
                verify_hs256_jwt(tok, self.TEST_SECRET, self.TEST_ISS, self.TEST_AUD, now_epoch=now)

        bad_typ = _make_hs256_jwt(base, self.TEST_SECRET, header={"alg": "HS256", "typ": "at+jwt"})
        with self.assertRaises(ValueError):
            verify_hs256_jwt(bad_typ, self.TEST_SECRET, self.TEST_ISS, self.TEST_AUD, now_epoch=now)

        bad_sub = _make_hs256_jwt({**base, "sub": "../etc/passwd"}, self.TEST_SECRET)
        with self.assertRaises(ValueError):
            verify_hs256_jwt(bad_sub, self.TEST_SECRET, self.TEST_ISS, self.TEST_AUD, now_epoch=now)

        bad_iat = _make_hs256_jwt({**base, "iat": "not-a-number"}, self.TEST_SECRET)
        with self.assertRaises(ValueError):
            verify_hs256_jwt(bad_iat, self.TEST_SECRET, self.TEST_ISS, self.TEST_AUD, now_epoch=now)

        # In production without CG_JWT_ISSUER / SUPABASE_URL, Bearer JWT must fail closed (503)
        valid_tok = _make_hs256_jwt(base, self.TEST_SECRET)
        with patch.dict(
            os.environ,
            {"CG_ENV": "production", "SUPABASE_JWT_SECRET": self.TEST_SECRET, "CG_JWT_ISSUER": "", "SUPABASE_URL": ""},
            clear=False,
        ):
            client = TestClient(app)
            r = client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {valid_tok}"})
            self.assertEqual(r.status_code, 503)

    def test_pagination_and_postgres_fail_closed_when_uninstalled(self):
        """Verify SQLite pagination and that PostgresNotificationRepository fails closed without SQLite fallback."""
        for i in range(3):
            self.svc.process_official_warning("page-user", self._sample_warning(f"WARN-PAGE-{i}"))
        page1 = self.svc.list_notifications("page-user", limit=2, offset=0)
        page2 = self.svc.list_notifications("page-user", limit=2, offset=2)
        self.assertEqual(len(page1), 2)
        self.assertEqual(len(page2), 1)
        self.assertNotEqual(page1[0].notification_id, page2[0].notification_id)

        with self.assertRaises(ValueError):
            PostgresNotificationRepository("")
        # When psycopg is not installed, configuring postgres:// must raise RuntimeError (no silent SQLite fallback)
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://user:pass@localhost:5432/db"}, clear=False):
            with self.assertRaises(RuntimeError):
                NotificationService()

    def test_jwt_validation_rules(self):
        """Validate signature, alg=none rejection, exp, nbf, iss, aud, and sub."""
        now = int(time.time())
        base = {"sub": "user-uuid-123", "iss": self.TEST_ISS, "aud": self.TEST_AUD, "exp": now + 300}

        # Valid
        tok = _make_hs256_jwt(base, self.TEST_SECRET)
        claims = verify_hs256_jwt(tok, self.TEST_SECRET, self.TEST_ISS, self.TEST_AUD, now_epoch=now)
        self.assertEqual(claims["sub"], "user-uuid-123")

        # Tampered signature
        tampered = tok[:-4] + ("AAAA" if not tok.endswith("AAAA") else "BBBB")
        with self.assertRaises(ValueError):
            verify_hs256_jwt(tampered, self.TEST_SECRET, self.TEST_ISS, self.TEST_AUD, now_epoch=now)

        # alg=none attack rejected
        alg_none = _make_hs256_jwt(base, self.TEST_SECRET, header={"alg": "none", "typ": "JWT"})
        with self.assertRaises(ValueError):
            verify_hs256_jwt(alg_none, self.TEST_SECRET, self.TEST_ISS, self.TEST_AUD, now_epoch=now)

        # Expired token
        expired = _make_hs256_jwt({**base, "exp": now - 10}, self.TEST_SECRET)
        with self.assertRaises(ValueError):
            verify_hs256_jwt(expired, self.TEST_SECRET, self.TEST_ISS, self.TEST_AUD, now_epoch=now)

        # Invalid issuer / audience
        bad_iss = _make_hs256_jwt({**base, "iss": "https://evil.example/auth/v1"}, self.TEST_SECRET)
        with self.assertRaises(ValueError):
            verify_hs256_jwt(bad_iss, self.TEST_SECRET, self.TEST_ISS, self.TEST_AUD, now_epoch=now)

        bad_aud = _make_hs256_jwt({**base, "aud": "anon"}, self.TEST_SECRET)
        with self.assertRaises(ValueError):
            verify_hs256_jwt(bad_aud, self.TEST_SECRET, self.TEST_ISS, self.TEST_AUD, now_epoch=now)

    def test_production_mode_jwt_api_and_cross_user_isolation(self):
        """Production mode requires valid Bearer JWT, ignores X-User-Id spoofing, and isolates users."""
        now = int(time.time())
        tok_alice = _make_hs256_jwt(
            {"sub": "prod-alice", "iss": self.TEST_ISS, "aud": self.TEST_AUD, "exp": now + 600},
            self.TEST_SECRET,
        )
        tok_bob = _make_hs256_jwt(
            {"sub": "prod-bob", "iss": self.TEST_ISS, "aud": self.TEST_AUD, "exp": now + 600},
            self.TEST_SECRET,
        )
        tok_exp = _make_hs256_jwt(
            {"sub": "prod-alice", "iss": self.TEST_ISS, "aud": self.TEST_AUD, "exp": now - 60},
            self.TEST_SECRET,
        )

        # Generate a notification for prod-alice in isolated repo
        ev = self.svc.process_official_warning("prod-alice", self._sample_warning("WARN-PROD-1"))
        self.assertIsNotNone(ev)

        env_patch = {
            "CG_ENV": "production",
            "SUPABASE_JWT_SECRET": self.TEST_SECRET,
            "CG_JWT_ISSUER": self.TEST_ISS,
            "CG_JWT_AUDIENCE": self.TEST_AUD,
        }
        with patch.dict(os.environ, env_patch, clear=False), patch.object(
            notifications_routes, "_notification_service", self.svc
        ):
            client = TestClient(app)

            # Unauthenticated -> 401
            self.assertEqual(client.get("/api/v1/notifications").status_code, 401)
            # X-User-Id alone in production -> 403
            self.assertEqual(
                client.get("/api/v1/notifications", headers={"X-User-Id": "prod-alice"}).status_code, 403
            )
            # Expired Bearer -> 401
            self.assertEqual(
                client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {tok_exp}"}).status_code, 401
            )

            # Alice reads her notification even if attacker tries spoofing X-User-Id: prod-bob
            r_alice = client.get(
                "/api/v1/notifications",
                headers={"Authorization": f"Bearer {tok_alice}", "X-User-Id": "prod-bob"},
            )
            self.assertEqual(r_alice.status_code, 200)
            self.assertEqual(r_alice.json()["user_id"], "prod-alice")
            self.assertEqual(r_alice.json()["total"], 1)

            # Bob cannot read or mark Alice's notification as read
            r_bob = client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {tok_bob}"})
            self.assertEqual(r_bob.status_code, 200)
            self.assertEqual(r_bob.json()["total"], 0)
            r_bob_patch = client.patch(
                f"/api/v1/notifications/{ev.notification_id}/read",
                headers={"Authorization": f"Bearer {tok_bob}"},
            )
            self.assertEqual(r_bob_patch.status_code, 404)

            # Missing JWT secret in production -> fail closed 503
            with patch.dict(os.environ, {"SUPABASE_JWT_SECRET": "", "CG_JWT_SECRET": ""}, clear=False):
                r_unconf = client.get(
                    "/api/v1/notifications", headers={"Authorization": f"Bearer {tok_alice}"}
                )
                self.assertEqual(r_unconf.status_code, 503)


if __name__ == "__main__":
    unittest.main()
