"""
Unit & API tests for Day 11 Notification System, Meteo WAS Connector,
Delivery Adapters, Explicit Opt-In, and User-Scoped API Authentication.
All test fixtures are explicitly labelled is_sample_fixture=True and NEVER
sent to external providers.
"""

from datetime import datetime, timedelta
import json
from pathlib import Path
import tempfile
import unittest

from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.notifications.delivery import (
    EmailDeliveryAdapter,
    WebPushDeliveryAdapter,
)
from backend.src.notifications.meteo_connector import MeteoAPIError, MeteoWASConnector
from backend.src.notifications.models import DeliveryStatus, NotificationCategory
from backend.src.notifications.repository import SQLiteNotificationRepository
from backend.src.notifications.service import NotificationSafetyError, NotificationService
from backend.src.services.warning_service import (
    WarningService,
    WarningVerificationStatus,
)
from backend.tests.test_api_v1 import _asgi_request


def _asgi_with_user(
    method: str,
    path: str,
    user_id: str = "",
    json_body=None,
):
    """Helper calling the real ASGI app with optional X-User-Id header."""
    from backend.src.api.main import app

    body = json.dumps(json_body).encode("utf-8") if json_body is not None else b""
    headers = [(b"host", b"testserver")]
    if json_body is not None:
        headers.append((b"content-type", b"application/json"))
    if user_id:
        headers.append((b"x-user-id", user_id.encode("ascii")))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path.split("?")[0],
        "raw_path": path.encode("ascii"),
        "query_string": path.split("?")[1].encode("ascii") if "?" in path else b"",
        "headers": headers,
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }

    sent = []
    sent_req = False

    async def receive():
        nonlocal sent_req
        if not sent_req:
            sent_req = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(m):
        sent.append(m)

    async def _drive():
        await app(scope, receive, send)

    import asyncio
    asyncio.run(_drive())

    sc = 500
    chunks = []
    for msg in sent:
        if msg["type"] == "http.response.start":
            sc = msg["status"]
        elif msg["type"] == "http.response.body":
            chunks.append(msg.get("body", b""))
    return sc, b"".join(chunks)


class TestNotificationSystem(unittest.TestCase):
    """Test suite for Day 11 notification generation, delivery, safety, and auth."""

    def setUp(self):
        self.now = datetime(2026, 11, 25, 19, 30, tzinfo=COLOMBO_TZ)
        self.warn_svc = WarningService()
        self._tmp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.repo = SQLiteNotificationRepository(db_path=Path(self._tmp_dir.name) / "notif_unit.db")
        self.notif_svc = NotificationService(repository=self.repo)

    def tearDown(self):
        self._tmp_dir.cleanup()

    def _make_sample_warning(self, **overrides):
        raw = {
            "warning_id": "SAMPLE-DMC-100",
            "issuing_authority": "Disaster Management Centre (DMC)",
            "hazard_type": "flood",
            "official_warning_title": "Sample Kalu Ganga Flood Bulletin",
            "warning_reference_number": "DMC/FL/2026/100",
            "warning_level": "Level 2",
            "affected_districts": ["Ratnapura"],
            "affected_dsds": ["Ratnapura"],
            "affected_river_basins": ["Kalu Ganga"],
            "geographic_scope_level": "basin",
            "issued_timestamp": (self.now - timedelta(hours=1)).isoformat(),
            "valid_from_timestamp": (self.now - timedelta(hours=1)).isoformat(),
            "valid_until_timestamp": (self.now + timedelta(hours=12)).isoformat(),
            "original_language": "si",
            "original_text": "කළු ගඟ ජල මට්ටම ඉහළ යාම",
            "original_bulletin_url": "https://www.dmc.gov.lk/",
            "publication_format": "PDF",
            "retrieval_timestamp": self.now.isoformat(),
            "verification_status": WarningVerificationStatus.VERIFIED_OFFICIAL_BULLETIN.value,
            "source_provenance": "SAMPLE_FIXTURE",
            "is_sample_fixture": True,
        }
        raw.update(overrides)
        return self.warn_svc.validate_and_normalize(raw, reference_time=self.now)

    def test_generation_dedup_update_withdrawal_and_expiration(self):
        """Verify creation, duplicate prevention, material update, withdrawal, and expiration."""
        w1 = self._make_sample_warning()
        n1 = self.notif_svc.process_official_warning("user-1", w1)
        self.assertIsNotNone(n1)
        self.assertEqual(n1.category, NotificationCategory.FLOOD_WARNING.value)
        self.assertEqual(n1.original_language, "si")
        self.assertEqual(n1.delivery_records[0].status, DeliveryStatus.DELIVERED.value)

        # Duplicate unchanged warning -> None
        self.assertIsNone(self.notif_svc.process_official_warning("user-1", w1))

        # Material update -> warning_update
        w_upd = self._make_sample_warning(warning_level="Level 3")
        n_upd = self.notif_svc.process_official_warning("user-1", w_upd)
        self.assertIsNotNone(n_upd)
        self.assertEqual(n_upd.category, NotificationCategory.WARNING_UPDATE.value)

        # Withdrawal -> warning_withdrawal
        w_wd = self._make_sample_warning(is_withdrawn=True, withdrawal_notice_ref="DMC/WD/100")
        n_wd = self.notif_svc.process_official_warning("user-1", w_wd)
        self.assertIsNotNone(n_wd)
        self.assertEqual(n_wd.category, NotificationCategory.WARNING_WITHDRAWAL.value)

        # Expiration -> warning_expiration (status='expired', never 'active')
        w_exp = self._make_sample_warning(
            warning_id="SAMPLE-EXP-2",
            valid_until_timestamp=(self.now - timedelta(hours=1)).isoformat(),
        )
        n_exp = self.notif_svc.process_official_warning("user-1", w_exp)
        self.assertIsNotNone(n_exp)
        self.assertEqual(n_exp.category, NotificationCategory.WARNING_EXPIRATION.value)
        self.assertEqual(n_exp.warning_status, "expired")

    def test_explicit_opt_in_and_external_delivery_guards(self):
        """External channels require explicit opt-in, configured credentials, and non-synthetic verified data."""
        with self.assertRaises(ValueError):
            self.notif_svc.update_preferences(
                "user-1", ["flood"], ["Ratnapura"], [], [], "en", ["in_app", "email"], False
            )
        with self.assertRaises(ValueError):
            self.notif_svc.create_subscription("user-1", "email", ["flood"], [], [], explicit_opt_in=False)

        # Enable email with explicit opt-in; sample fixture must still be BLOCKED from external send
        prefs = self.notif_svc.update_preferences(
            "user-1", ["flood"], ["Ratnapura"], [], [], "en", ["in_app", "email"], True
        )
        w_sample = self._make_sample_warning(is_sample_fixture=True)
        ev_sample = self.notif_svc.process_official_warning("user-1", w_sample)
        email_rec = [r for r in ev_sample.delivery_records if r.channel == "email"][0]
        self.assertEqual(email_rec.status, DeliveryStatus.BLOCKED_SAFETY_GUARD.value)
        self.assertFalse(email_rec.provider_confirmed)

        # Real non-sample verified warning with unconfigured SMTP/VAPID -> SKIPPED_UNCONFIGURED
        w_real_shape = self._make_sample_warning(warning_id="REAL-SHAPE-1", is_sample_fixture=False)
        ev_real = self.notif_svc.process_official_warning("user-1", w_real_shape)
        email_rec_2 = [r for r in ev_real.delivery_records if r.channel == "email"][0]
        self.assertEqual(email_rec_2.status, DeliveryStatus.SKIPPED_UNCONFIGURED.value)
        self.assertFalse(email_rec_2.provider_confirmed)
        self.assertEqual(
            WebPushDeliveryAdapter().deliver(ev_real, prefs).status,
            DeliveryStatus.SKIPPED_NO_CONSENT.value,
        )

    def test_prototype_assessment_blocked_from_official_notifications(self):
        """Prototype risk scores or arbitrary dicts must raise NotificationSafetyError."""
        with self.assertRaises(NotificationSafetyError):
            self.notif_svc.process_official_warning("user-1", {"risk_category": "High", "is_official_warning": False})

    def test_read_unread_and_filtering(self):
        """Verify unread count, filtering, and mark_as_read."""
        w = self._make_sample_warning()
        ev = self.notif_svc.process_official_warning("user-2", w)
        self.assertEqual(self.notif_svc.get_unread_count("user-2"), 1)
        self.assertEqual(len(self.notif_svc.list_notifications("user-2", unread_only=True)), 1)

        self.notif_svc.mark_as_read("user-2", ev.notification_id)
        self.assertEqual(self.notif_svc.get_unread_count("user-2"), 0)
        self.assertEqual(len(self.notif_svc.list_notifications("user-2", unread_only=True)), 0)

    def test_meteo_was_connector_auth_and_normalization(self):
        """MeteoWASConnector must raise MeteoAPIError without key and normalize valid WAS JSON."""
        conn_no_key = MeteoWASConnector(api_key="")
        with self.assertRaises(MeteoAPIError):
            conn_no_key.fetch_warnings_changes()

        conn = MeteoWASConnector(api_key="DUMMY_TEST_KEY")
        norm = conn.normalize_was_item(
            {
                "id": "999",
                "name": "Heavy Rain Advisory",
                "warning_label": "Amber",
                "districts": ["Ratnapura"],
                "divisions": ["Elapatha"],
                "issued_at": self.now.isoformat(),
                "valid_until": (self.now + timedelta(hours=6)).isoformat(),
                "summary": "Sample WAS summary",
                "edition": 1,
            },
            lang="en",
            retrieval_time=self.now,
        )
        self.assertEqual(norm.warning_id, "METEO-999")
        self.assertEqual(norm.issuing_authority, "Department of Meteorology, Sri Lanka")

    def test_notification_api_auth_and_user_isolation(self):
        """Notification endpoints require X-User-Id (401 if missing) and isolate per-user data."""
        sc_unauth, _ = _asgi_with_user("GET", "/api/v1/notifications", user_id="")
        self.assertEqual(sc_unauth, 401)

        # User A updates preferences
        sc_put, body_put = _asgi_with_user(
            "PUT",
            "/api/v1/notification-preferences",
            user_id="user-a",
            json_body={
                "hazard_types": ["flood"],
                "districts": ["Ratnapura"],
                "dsds": [],
                "river_basins": ["Kalu Ganga"],
                "preferred_language": "si",
                "enabled_channels": ["in_app"],
                "explicit_external_opt_in": False,
            },
        )
        self.assertEqual(sc_put, 200)
        self.assertEqual(json.loads(body_put)["preferred_language"], "si")

        # User B still has default 'en' preferences (isolated)
        sc_b, body_b = _asgi_with_user("GET", "/api/v1/notification-preferences", user_id="user-b")
        self.assertEqual(sc_b, 200)
        self.assertEqual(json.loads(body_b)["preferred_language"], "en")

        # Subscription create & delete isolation
        sc_sub, body_sub = _asgi_with_user(
            "POST",
            "/api/v1/notification-subscriptions",
            user_id="user-a",
            json_body={"channel": "in_app", "hazard_types": ["flood"], "districts": ["Ratnapura"], "river_basins": [], "explicit_opt_in": False},
        )
        self.assertEqual(sc_sub, 201)
        sub_id = json.loads(body_sub)["subscription_id"]

        # User B cannot delete User A's subscription
        sc_del_b, _ = _asgi_with_user("DELETE", f"/api/v1/notification-subscriptions/{sub_id}", user_id="user-b")
        self.assertEqual(sc_del_b, 404)

        sc_del_a, _ = _asgi_with_user("DELETE", f"/api/v1/notification-subscriptions/{sub_id}", user_id="user-a")
        self.assertEqual(sc_del_a, 200)


if __name__ == "__main__":
    unittest.main()
