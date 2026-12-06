"""
Live PostgreSQL Integration & SQLite-vs-PostgreSQL Parity Tests.

Requires CG_TEST_POSTGRES_URL to point to an isolated, disposable PostgreSQL
test database (e.g. postgresql://cg_test:cg_test_pw_isolated@127.0.0.1:55432/climateguard_test).
Automatically skipped when CG_TEST_POSTGRES_URL is not set so standard offline
unit test runs remain safe.
"""

from __future__ import annotations

import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from backend.src.notifications.models import (
    DeliveryRecord,
    NotificationEvent,
    NotificationSubscription,
    UserNotificationPreferences,
)
from backend.src.notifications.repository import (
    NotificationRepository,
    PostgresNotificationRepository,
    SQLiteNotificationRepository,
)

PG_URL = os.getenv("CG_TEST_POSTGRES_URL", "").strip()
pytestmark = pytest.mark.skipif(
    not PG_URL,
    reason="CG_TEST_POSTGRES_URL not set; skipping live PostgreSQL integration tests.",
)


def _uid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def _make_event(
    user_id: str,
    warning_id: str,
    idempotency_key: str,
    *,
    category: str = "flood_warning",
    hazard_type: str = "flood",
    created_at: str = "2026-12-06T12:00:00Z",
    material_hash: str = "hash-1",
    null_optionals: bool = False,
) -> NotificationEvent:
    return NotificationEvent(
        notification_id=_uid("notif"),
        user_id=user_id,
        idempotency_key=idempotency_key,
        category=category,
        warning_id=warning_id,
        issuing_authority="Department of Irrigation",
        hazard_type=hazard_type,
        official_warning_title="Kelani Basin Flood Watch",
        warning_level=None if null_optionals else "Alert",
        affected_areas=["Colombo", "Gampaha"],
        issued_timestamp="2026-12-06T11:30:00Z",
        valid_until_timestamp=None if null_optionals else "2026-12-07T11:30:00Z",
        original_language="en",
        original_text=None if null_optionals else "Water level rising at Nagalagam Street.",
        original_bulletin_url="https://irrigation.gov.lk/bulletins/test",
        retrieval_timestamp="2026-12-06T11:35:00Z",
        source_provenance="official_irrigation_rss",
        verification_status="verified",
        warning_status="active",
        material_hash=material_hash,
        created_at=created_at,
        read=False,
        read_at=None,
        is_sample_fixture=False,
        emergency_hotline="117 (Sri Lanka DMC)",
        delivery_records=[
            DeliveryRecord(
                delivery_id=_uid("deliv"),
                channel="in_app",
                status="delivered",
                attempted_at=created_at,
                provider_confirmed=True,
                detail="Stored in inbox",
            )
        ],
    )


@pytest.fixture()
def pg_repo():
    repo = PostgresNotificationRepository(PG_URL, min_pool_size=1, max_pool_size=6)
    yield repo
    repo.close()


def test_postgres_ping_and_idempotent_initialize(pg_repo: PostgresNotificationRepository):
    assert pg_repo.ping() is True
    # Re-running initialize() on an already migrated DB must succeed cleanly
    pg_repo.initialize()
    assert pg_repo.ping() is True


def test_postgres_preferences_and_subscriptions_crud(pg_repo: PostgresNotificationRepository):
    user_a = _uid("user-a")
    assert pg_repo.get_preferences(user_a) is None

    prefs = UserNotificationPreferences(
        user_id=user_a,
        hazard_types=["flood", "landslide"],
        districts=["Colombo", "Kalutara"],
        dsds=["Thimbirigasyaya"],
        river_basins=["Kelani"],
        preferred_language="si",
        enabled_channels=["in_app", "email"],
        explicit_external_opt_in=True,
        updated_at="2026-12-06T10:00:00Z",
    )
    saved = pg_repo.upsert_preferences(prefs)
    assert saved.to_dict() == prefs.to_dict()

    loaded = pg_repo.get_preferences(user_a)
    assert loaded is not None
    assert loaded.to_dict() == prefs.to_dict()

    # Update existing preferences
    updated_prefs = UserNotificationPreferences(
        user_id=user_a,
        hazard_types=["flood"],
        districts=["Gampaha"],
        dsds=[],
        river_basins=["Kelani"],
        preferred_language="ta",
        enabled_channels=["in_app"],
        explicit_external_opt_in=False,
        updated_at="2026-12-06T10:05:00Z",
    )
    pg_repo.upsert_preferences(updated_prefs)
    reloaded = pg_repo.get_preferences(user_a)
    assert reloaded is not None
    assert reloaded.to_dict() == updated_prefs.to_dict()

    # Subscriptions CRUD
    sub = NotificationSubscription(
        subscription_id=_uid("sub"),
        user_id=user_a,
        channel="email",
        hazard_types=["flood"],
        districts=["Colombo"],
        river_basins=["Kelani"],
        explicit_opt_in=True,
        active=True,
        created_at="2026-12-06T10:10:00Z",
    )
    pg_repo.create_subscription(sub)
    subs = pg_repo.list_subscriptions(user_a)
    assert len(subs) == 1
    assert subs[0].to_dict() == sub.to_dict()

    assert pg_repo.delete_subscription(user_a, sub.subscription_id) is True
    assert pg_repo.delete_subscription(user_a, sub.subscription_id) is False
    assert pg_repo.list_subscriptions(user_a) == []


def test_postgres_null_preservation_and_idempotency(pg_repo: PostgresNotificationRepository):
    user = _uid("user-null")
    wid = _uid("warn")
    ikey = _uid("ikey")

    assert pg_repo.get_last_material_hash(user, wid) is None
    assert pg_repo.has_idempotency_key(ikey) is False

    ev = _make_event(user, wid, ikey, null_optionals=True)
    inserted = pg_repo.save_event_and_state(ev)
    assert inserted is not None
    assert inserted.notification_id == ev.notification_id
    assert pg_repo.save_event_and_state(ev) is None  # duplicate idempotency key

    assert pg_repo.has_idempotency_key(ikey) is True
    assert pg_repo.get_last_material_hash(user, wid) == ev.material_hash

    items = pg_repo.list_notifications(user)
    assert len(items) == 1
    stored = items[0]
    assert stored.warning_level is None
    assert stored.valid_until_timestamp is None
    assert stored.original_text is None
    assert stored.read_at is None
    assert stored.read is False


def test_postgres_filtering_pagination_and_read_state(pg_repo: PostgresNotificationRepository):
    user = _uid("user-page")
    e1 = _make_event(user, _uid("w1"), _uid("k1"), category="flood_warning", hazard_type="flood", created_at="2026-12-06T10:01:00Z")
    e2 = _make_event(user, _uid("w2"), _uid("k2"), category="landslide_warning", hazard_type="landslide", created_at="2026-12-06T10:02:00Z")
    e3 = _make_event(user, _uid("w3"), _uid("k3"), category="flood_warning", hazard_type="flood", created_at="2026-12-06T10:03:00Z")

    for e in (e1, e2, e3):
        assert pg_repo.save_event_and_state(e) is not None

    assert pg_repo.get_unread_count(user) == 3

    # Ordered newest first
    all_items = pg_repo.list_notifications(user)
    assert [x.notification_id for x in all_items] == [e3.notification_id, e2.notification_id, e1.notification_id]

    # Pagination
    page1 = pg_repo.list_notifications(user, limit=2, offset=0)
    page2 = pg_repo.list_notifications(user, limit=2, offset=2)
    assert [x.notification_id for x in page1] == [e3.notification_id, e2.notification_id]
    assert [x.notification_id for x in page2] == [e1.notification_id]

    # Category & hazard filtering
    assert len(pg_repo.list_notifications(user, category="landslide_warning")) == 1
    assert len(pg_repo.list_notifications(user, hazard_type="flood")) == 2

    # Mark as read
    updated = pg_repo.mark_as_read(user, e2.notification_id, "2026-12-06T10:05:00Z")
    assert updated is not None
    assert updated.read is True
    assert updated.read_at == "2026-12-06T10:05:00Z"
    assert pg_repo.get_unread_count(user) == 2
    unread = pg_repo.list_notifications(user, unread_only=True)
    assert [x.notification_id for x in unread] == [e3.notification_id, e1.notification_id]


def test_postgres_cross_user_isolation(pg_repo: PostgresNotificationRepository):
    user_a = _uid("iso-a")
    user_b = _uid("iso-b")

    sub_a = NotificationSubscription(
        subscription_id=_uid("sub-a"),
        user_id=user_a,
        channel="in_app",
        hazard_types=["flood"],
        districts=["Colombo"],
        river_basins=[],
        explicit_opt_in=False,
        active=True,
        created_at="2026-12-06T10:00:00Z",
    )
    pg_repo.create_subscription(sub_a)
    ev_a = _make_event(user_a, _uid("w-a"), _uid("k-a"))
    assert pg_repo.save_event_and_state(ev_a) is not None

    assert pg_repo.list_subscriptions(user_b) == []
    assert pg_repo.delete_subscription(user_b, sub_a.subscription_id) is False
    assert pg_repo.list_notifications(user_b) == []
    assert pg_repo.get_unread_count(user_b) == 0
    assert pg_repo.mark_as_read(user_b, ev_a.notification_id, "2026-12-06T10:10:00Z") is None
    assert pg_repo.get_unread_count(user_a) == 1


def test_postgres_concurrent_idempotent_writes_and_preference_updates(pg_repo: PostgresNotificationRepository):
    user = _uid("user-conc")
    wid = _uid("warn-conc")
    shared_ikey = _uid("shared-ikey")

    barrier = threading.Barrier(8)

    def _try_save(idx: int) -> bool:
        barrier.wait(timeout=10)
        ev = _make_event(user, wid, shared_ikey, material_hash=f"hash-{idx}")
        return pg_repo.save_event_and_state(ev) is not None

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(_try_save, range(8)))

    assert results.count(True) == 1
    assert results.count(False) == 7
    assert pg_repo.get_unread_count(user) == 1

    # Concurrent preference upserts must all succeed without deadlock or corruption
    barrier2 = threading.Barrier(6)

    def _try_upsert(idx: int) -> str:
        barrier2.wait(timeout=10)
        p = UserNotificationPreferences(
            user_id=user,
            hazard_types=["flood"],
            districts=[f"District-{idx}"],
            dsds=[],
            river_basins=[],
            preferred_language="en",
            enabled_channels=["in_app"],
            explicit_external_opt_in=False,
            updated_at=f"2026-12-06T11:00:0{idx}Z",
        )
        pg_repo.upsert_preferences(p)
        return p.districts[0]

    with ThreadPoolExecutor(max_workers=6) as pool:
        candidates = list(pool.map(_try_upsert, range(6)))

    final_prefs = pg_repo.get_preferences(user)
    assert final_prefs is not None
    assert final_prefs.districts[0] in candidates


def test_postgres_transaction_rollback_and_restart_persistence():
    user = _uid("user-restart")
    wid = _uid("warn-restart")
    ikey = _uid("ikey-restart")

    repo1 = PostgresNotificationRepository(PG_URL, min_pool_size=1, max_pool_size=2)
    ev = _make_event(user, wid, ikey)
    assert repo1.save_event_and_state(ev) is not None
    assert repo1.mark_as_read(user, ev.notification_id, "2026-12-06T12:30:00Z") is not None

    # Verify explicit transaction rollback leaves no partial state
    rollback_user = _uid("user-rb")
    with pytest.raises(RuntimeError):
        with repo1._connect() as conn:
            with conn.transaction():
                conn.execute(
                    """
                    INSERT INTO notification_preferences (
                        user_id, hazard_types, districts, dsds, river_basins,
                        preferred_language, enabled_channels, explicit_external_opt_in, updated_at
                    ) VALUES (%s, '[]'::jsonb, '[]'::jsonb, '[]'::jsonb, '[]'::jsonb, 'en', '["in_app"]'::jsonb, false, '2026-12-06T12:00:00Z')
                    """,
                    (rollback_user,),
                )
                raise RuntimeError("Simulated mid-transaction failure")
    assert repo1.get_preferences(rollback_user) is None
    repo1.close()

    # Fresh repository instance simulating backend restart
    repo2 = PostgresNotificationRepository(PG_URL, min_pool_size=1, max_pool_size=2)
    try:
        items = repo2.list_notifications(user)
        assert len(items) == 1
        assert items[0].read is True
        assert items[0].read_at == "2026-12-06T12:30:00Z"
        assert repo2.get_last_material_hash(user, wid) == ev.material_hash
    finally:
        repo2.close()

    # Unreachable DSN must fail closed with password redacted and clean pool shutdown
    secret_pw = "super_secret_pg_pw_999"
    bad_dsn = f"postgresql://baduser:{secret_pw}@127.0.0.1:59999/nodb?connect_timeout=1"
    with pytest.raises(RuntimeError) as exc_info:
        PostgresNotificationRepository(bad_dsn, min_pool_size=1, max_pool_size=1)
    assert secret_pw not in str(exc_info.value)


def _run_parity_scenario(repo: NotificationRepository, tag: str) -> dict:
    u1 = f"parity-u1-{tag}"
    u2 = f"parity-u2-{tag}"
    w1 = f"parity-w1-{tag}"
    w2 = f"parity-w2-{tag}"

    missing_pref = repo.get_preferences(u1)
    prefs = UserNotificationPreferences(
        user_id=u1,
        hazard_types=["flood", "landslide"],
        districts=["Colombo"],
        dsds=["Colombo"],
        river_basins=["Kelani"],
        preferred_language="en",
        enabled_channels=["in_app"],
        explicit_external_opt_in=False,
        updated_at="2026-12-06T09:00:00Z",
    )
    upserted = repo.upsert_preferences(prefs).to_dict()
    loaded_pref = repo.get_preferences(u1).to_dict()

    sub = NotificationSubscription(
        subscription_id=f"sub-{tag}",
        user_id=u1,
        channel="in_app",
        hazard_types=["flood"],
        districts=["Colombo"],
        river_basins=["Kelani"],
        explicit_opt_in=False,
        active=True,
        created_at="2026-12-06T09:01:00Z",
    )
    repo.create_subscription(sub)
    subs_before_del = [s.to_dict() for s in repo.list_subscriptions(u1)]
    del_wrong_user = repo.delete_subscription(u2, sub.subscription_id)
    del_owner = repo.delete_subscription(u1, sub.subscription_id)
    subs_after_del = [s.to_dict() for s in repo.list_subscriptions(u1)]

    e1 = NotificationEvent(
        notification_id=f"n1-{tag}",
        user_id=u1,
        idempotency_key=f"ik1-{tag}",
        category="flood_warning",
        warning_id=w1,
        issuing_authority="Department of Irrigation",
        hazard_type="flood",
        official_warning_title="Title 1",
        warning_level=None,
        affected_areas=["Colombo"],
        issued_timestamp="2026-12-06T09:10:00Z",
        valid_until_timestamp=None,
        original_language="en",
        original_text=None,
        original_bulletin_url="https://example.invalid/1",
        retrieval_timestamp="2026-12-06T09:11:00Z",
        source_provenance="official",
        verification_status="verified",
        warning_status="active",
        material_hash="mh-1",
        created_at="2026-12-06T09:12:00Z",
    )
    e2 = NotificationEvent(
        notification_id=f"n2-{tag}",
        user_id=u1,
        idempotency_key=f"ik2-{tag}",
        category="landslide_warning",
        warning_id=w2,
        issuing_authority="NBRO",
        hazard_type="landslide",
        official_warning_title="Title 2",
        warning_level="Level 2",
        affected_areas=["Kandy"],
        issued_timestamp="2026-12-06T09:20:00Z",
        valid_until_timestamp="2026-12-07T09:20:00Z",
        original_language="si",
        original_text="Landslide alert",
        original_bulletin_url="https://example.invalid/2",
        retrieval_timestamp="2026-12-06T09:21:00Z",
        source_provenance="official",
        verification_status="verified",
        warning_status="active",
        material_hash="mh-2",
        created_at="2026-12-06T09:22:00Z",
    )

    s1 = repo.save_event_and_state(e1)
    s1_dup = repo.save_event_and_state(e1)
    s2 = repo.save_event_and_state(e2)

    has_ik1 = repo.has_idempotency_key(e1.idempotency_key)
    has_missing_ik = repo.has_idempotency_key(f"missing-{tag}")
    mh1 = repo.get_last_material_hash(u1, w1)
    mh_missing = repo.get_last_material_hash(u2, w1)

    unread_before = repo.get_unread_count(u1)
    mark_wrong = repo.mark_as_read(u2, e1.notification_id, "2026-12-06T09:30:00Z")
    mark_ok = repo.mark_as_read(u1, e1.notification_id, "2026-12-06T09:30:00Z")
    unread_after = repo.get_unread_count(u1)

    all_list = [x.to_dict() for x in repo.list_notifications(u1)]
    unread_list = [x.to_dict() for x in repo.list_notifications(u1, unread_only=True)]
    paged_list = [x.to_dict() for x in repo.list_notifications(u1, limit=1, offset=1)]
    flood_list = [x.to_dict() for x in repo.list_notifications(u1, hazard_type="flood")]

    return {
        "missing_pref": missing_pref,
        "upserted": upserted,
        "loaded_pref": loaded_pref,
        "subs_before_del": subs_before_del,
        "del_wrong_user": del_wrong_user,
        "del_owner": del_owner,
        "subs_after_del": subs_after_del,
        "s1": s1.to_dict() if s1 else None,
        "s1_dup": s1_dup.to_dict() if s1_dup else None,
        "s2": s2.to_dict() if s2 else None,
        "has_ik1": has_ik1,
        "has_missing_ik": has_missing_ik,
        "mh1": mh1,
        "mh_missing": mh_missing,
        "unread_before": unread_before,
        "mark_wrong": mark_wrong.to_dict() if mark_wrong else None,
        "mark_ok": mark_ok.to_dict() if mark_ok else None,
        "unread_after": unread_after,
        "all_list": all_list,
        "unread_list": unread_list,
        "paged_list": paged_list,
        "flood_list": flood_list,
    }


def test_sqlite_postgres_parity(tmp_path: Path):
    tag = uuid.uuid4().hex[:8]
    sqlite_repo = SQLiteNotificationRepository(str(tmp_path / "parity.db"))
    pg_repo = PostgresNotificationRepository(PG_URL, min_pool_size=1, max_pool_size=3)
    try:
        sqlite_out = _run_parity_scenario(sqlite_repo, tag)
        pg_out = _run_parity_scenario(pg_repo, tag)
        assert sqlite_out == pg_out
    finally:
        pg_repo.close()
