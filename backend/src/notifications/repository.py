"""Persistent Notification Repository (SQLite local + PostgreSQL-compatible abstraction)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from typing import Iterator, List, Optional

from backend.config import DATA_DIR
from backend.src.notifications.models import (
    DeliveryRecord,
    NotificationEvent,
    NotificationSubscription,
    UserNotificationPreferences,
)

DEFAULT_NOTIFICATIONS_DB_PATH = DATA_DIR / "notifications.db"
MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"


class NotificationRepository(ABC):
    """Abstract storage interface for user preferences, subscriptions, and inbox events."""

    @abstractmethod
    def initialize(self) -> None:
        """Apply schema migrations idempotently."""

    @abstractmethod
    def ping(self) -> bool:
        """Return True if database is reachable."""

    @abstractmethod
    def get_preferences(self, user_id: str) -> Optional[UserNotificationPreferences]:
        """Return stored preferences for user_id, or None if not yet created."""

    @abstractmethod
    def upsert_preferences(self, prefs: UserNotificationPreferences) -> UserNotificationPreferences:
        """Insert or update user preferences transactionally."""

    @abstractmethod
    def create_subscription(self, sub: NotificationSubscription) -> NotificationSubscription:
        """Persist a new notification subscription."""

    @abstractmethod
    def list_subscriptions(self, user_id: str) -> List[NotificationSubscription]:
        """List subscriptions owned by user_id."""

    @abstractmethod
    def delete_subscription(self, user_id: str, subscription_id: str) -> bool:
        """Delete subscription_id only if owned by user_id."""

    @abstractmethod
    def get_last_material_hash(self, user_id: str, warning_id: str) -> Optional[str]:
        """Return last recorded material hash for (user_id, warning_id), or None."""

    @abstractmethod
    def has_idempotency_key(self, idempotency_key: str) -> bool:
        """Return True if idempotency_key already exists."""

    @abstractmethod
    def save_event_and_state(self, event: NotificationEvent) -> Optional[NotificationEvent]:
        """Atomically persist NotificationEvent and update notification_warning_state; return None on idempotency conflict."""

    @abstractmethod
    def list_notifications(
        self,
        user_id: str,
        unread_only: bool = False,
        category: Optional[str] = None,
        hazard_type: Optional[str] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> List[NotificationEvent]:
        """List notifications owned by user_id ordered newest first."""

    @abstractmethod
    def get_unread_count(self, user_id: str) -> int:
        """Count unread notifications owned by user_id."""

    @abstractmethod
    def mark_as_read(self, user_id: str, notification_id: str, read_at: str) -> Optional[NotificationEvent]:
        """Mark notification_id as read only if owned by user_id."""


class SQLiteNotificationRepository(NotificationRepository):
    """Transaction-safe SQLite implementation of NotificationRepository."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path) if db_path else Path(
            os.getenv("CG_NOTIFICATIONS_DB_PATH", str(DEFAULT_NOTIFICATIONS_DB_PATH))
        )
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA journal_mode = WAL")
            yield conn
        finally:
            conn.close()

    def initialize(self) -> None:
        sql_path = MIGRATIONS_DIR / "001_notifications_sqlite.sql"
        ddl = sql_path.read_text(encoding="utf-8")
        with self._connect() as conn:
            conn.executescript(ddl)
            conn.execute("BEGIN IMMEDIATE")
            try:
                existing = conn.execute(
                    "SELECT 1 FROM schema_migrations WHERE version = ?", ("001_notifications",)
                ).fetchone()
                if not existing:
                    conn.execute(
                        "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                        ("001_notifications", datetime.now(timezone.utc).isoformat()),
                    )
                conn.execute("COMMIT")
            except Exception:
                try:
                    conn.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise

    def ping(self) -> bool:
        try:
            with self._connect() as conn:
                conn.execute("SELECT 1").fetchone()
            return True
        except sqlite3.Error:
            return False

    def get_preferences(self, user_id: str) -> Optional[UserNotificationPreferences]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM notification_preferences WHERE user_id = ?", (user_id,)
            ).fetchone()
        if not row:
            return None
        return UserNotificationPreferences(
            user_id=row["user_id"],
            hazard_types=json.loads(row["hazard_types"]),
            districts=json.loads(row["districts"]),
            dsds=json.loads(row["dsds"]),
            river_basins=json.loads(row["river_basins"]),
            preferred_language=row["preferred_language"],
            enabled_channels=json.loads(row["enabled_channels"]),
            explicit_external_opt_in=bool(row["explicit_external_opt_in"]),
            updated_at=row["updated_at"],
        )

    def upsert_preferences(self, prefs: UserNotificationPreferences) -> UserNotificationPreferences:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.execute(
                    """
                    INSERT INTO notification_preferences (
                        user_id, hazard_types, districts, dsds, river_basins,
                        preferred_language, enabled_channels, explicit_external_opt_in, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(user_id) DO UPDATE SET
                        hazard_types = excluded.hazard_types,
                        districts = excluded.districts,
                        dsds = excluded.dsds,
                        river_basins = excluded.river_basins,
                        preferred_language = excluded.preferred_language,
                        enabled_channels = excluded.enabled_channels,
                        explicit_external_opt_in = excluded.explicit_external_opt_in,
                        updated_at = excluded.updated_at
                    """,
                    (
                        prefs.user_id,
                        json.dumps(prefs.hazard_types),
                        json.dumps(prefs.districts),
                        json.dumps(prefs.dsds),
                        json.dumps(prefs.river_basins),
                        prefs.preferred_language,
                        json.dumps(prefs.enabled_channels),
                        1 if prefs.explicit_external_opt_in else 0,
                        prefs.updated_at,
                    ),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return prefs

    def create_subscription(self, sub: NotificationSubscription) -> NotificationSubscription:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.execute(
                    """
                    INSERT INTO notification_subscriptions (
                        subscription_id, user_id, channel, hazard_types,
                        districts, river_basins, explicit_opt_in, active, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sub.subscription_id,
                        sub.user_id,
                        sub.channel,
                        json.dumps(sub.hazard_types),
                        json.dumps(sub.districts),
                        json.dumps(sub.river_basins),
                        1 if sub.explicit_opt_in else 0,
                        1 if sub.active else 0,
                        sub.created_at,
                    ),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return sub

    def list_subscriptions(self, user_id: str) -> List[NotificationSubscription]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM notification_subscriptions WHERE user_id = ? ORDER BY created_at DESC",
                (user_id,),
            ).fetchall()
        return [
            NotificationSubscription(
                subscription_id=r["subscription_id"],
                user_id=r["user_id"],
                channel=r["channel"],
                hazard_types=json.loads(r["hazard_types"]),
                districts=json.loads(r["districts"]),
                river_basins=json.loads(r["river_basins"]),
                explicit_opt_in=bool(r["explicit_opt_in"]),
                active=bool(r["active"]),
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def delete_subscription(self, user_id: str, subscription_id: str) -> bool:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                cur = conn.execute(
                    "DELETE FROM notification_subscriptions WHERE subscription_id = ? AND user_id = ?",
                    (subscription_id, user_id),
                )
                conn.execute("COMMIT")
                return cur.rowcount > 0
            except Exception:
                conn.execute("ROLLBACK")
                raise

    def get_last_material_hash(self, user_id: str, warning_id: str) -> Optional[str]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT last_material_hash FROM notification_warning_state WHERE user_id = ? AND warning_id = ?",
                (user_id, warning_id),
            ).fetchone()
        return row["last_material_hash"] if row else None

    def has_idempotency_key(self, idempotency_key: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM notification_events WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
        return row is not None

    def save_event_and_state(self, event: NotificationEvent) -> Optional[NotificationEvent]:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO notification_events (
                        notification_id, user_id, idempotency_key, category, warning_id,
                        issuing_authority, hazard_type, official_warning_title, warning_level,
                        affected_areas, issued_timestamp, valid_until_timestamp,
                        original_language, original_text, original_bulletin_url,
                        retrieval_timestamp, source_provenance, verification_status,
                        warning_status, material_hash, created_at, read, read_at,
                        is_sample_fixture, emergency_hotline, delivery_records
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        event.notification_id,
                        event.user_id,
                        event.idempotency_key,
                        event.category,
                        event.warning_id,
                        event.issuing_authority,
                        event.hazard_type,
                        event.official_warning_title,
                        event.warning_level,
                        json.dumps(event.affected_areas),
                        event.issued_timestamp,
                        event.valid_until_timestamp,
                        event.original_language,
                        event.original_text,
                        event.original_bulletin_url,
                        event.retrieval_timestamp,
                        event.source_provenance,
                        event.verification_status,
                        event.warning_status,
                        event.material_hash,
                        event.created_at,
                        1 if event.read else 0,
                        event.read_at,
                        1 if event.is_sample_fixture else 0,
                        event.emergency_hotline,
                        json.dumps([d.to_dict() for d in event.delivery_records]),
                    ),
                )
                if cur.rowcount == 0:
                    conn.execute("ROLLBACK")
                    return None
                conn.execute(
                    """
                    INSERT INTO notification_warning_state (user_id, warning_id, last_material_hash, updated_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(user_id, warning_id) DO UPDATE SET
                        last_material_hash = excluded.last_material_hash,
                        updated_at = excluded.updated_at
                    """,
                    (event.user_id, event.warning_id, event.material_hash, event.created_at),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return event

    @staticmethod
    def _row_to_event(row: sqlite3.Row) -> NotificationEvent:
        deliveries = [DeliveryRecord(**d) for d in json.loads(row["delivery_records"])]
        return NotificationEvent(
            notification_id=row["notification_id"],
            user_id=row["user_id"],
            idempotency_key=row["idempotency_key"],
            category=row["category"],
            warning_id=row["warning_id"],
            issuing_authority=row["issuing_authority"],
            hazard_type=row["hazard_type"],
            official_warning_title=row["official_warning_title"],
            warning_level=row["warning_level"],
            affected_areas=json.loads(row["affected_areas"]),
            issued_timestamp=row["issued_timestamp"],
            valid_until_timestamp=row["valid_until_timestamp"],
            original_language=row["original_language"],
            original_text=row["original_text"],
            original_bulletin_url=row["original_bulletin_url"],
            retrieval_timestamp=row["retrieval_timestamp"],
            source_provenance=row["source_provenance"],
            verification_status=row["verification_status"],
            warning_status=row["warning_status"],
            material_hash=row["material_hash"],
            created_at=row["created_at"],
            read=bool(row["read"]),
            read_at=row["read_at"],
            is_sample_fixture=bool(row["is_sample_fixture"]),
            emergency_hotline=row["emergency_hotline"],
            delivery_records=deliveries,
        )

    def list_notifications(
        self,
        user_id: str,
        unread_only: bool = False,
        category: Optional[str] = None,
        hazard_type: Optional[str] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> List[NotificationEvent]:
        clauses = ["user_id = ?"]
        params: List[object] = [user_id]
        if unread_only:
            clauses.append("read = 0")
        if category:
            clauses.append("category = ?")
            params.append(category)
        if hazard_type:
            clauses.append("hazard_type = ?")
            params.append(hazard_type)
        sql = f"SELECT * FROM notification_events WHERE {' AND '.join(clauses)} ORDER BY created_at DESC, rowid DESC"
        if limit is not None:
            sql += " LIMIT ? OFFSET ?"
            params.extend([max(1, int(limit)), max(0, int(offset))])
        with self._connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._row_to_event(r) for r in rows]

    def get_unread_count(self, user_id: str) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM notification_events WHERE user_id = ? AND read = 0",
                (user_id,),
            ).fetchone()
        return int(row["cnt"]) if row else 0

    def mark_as_read(self, user_id: str, notification_id: str, read_at: str) -> Optional[NotificationEvent]:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT * FROM notification_events WHERE notification_id = ? AND user_id = ?",
                    (notification_id, user_id),
                ).fetchone()
                if not row:
                    conn.execute("ROLLBACK")
                    return None
                if not row["read"]:
                    conn.execute(
                        "UPDATE notification_events SET read = 1, read_at = ? WHERE notification_id = ? AND user_id = ?",
                        (read_at, notification_id, user_id),
                    )
                    row = conn.execute(
                        "SELECT * FROM notification_events WHERE notification_id = ? AND user_id = ?",
                        (notification_id, user_id),
                    ).fetchone()
                conn.execute("COMMIT")
                return self._row_to_event(row)
            except Exception:
                conn.execute("ROLLBACK")
                raise


class PostgresNotificationRepository(NotificationRepository):
    """Production-quality PostgreSQL / Supabase repository using psycopg 3 parameterized SQL."""

    def __init__(self, database_url: str, min_pool_size: int = 1, max_pool_size: int = 5):
        if not database_url or not database_url.strip():
            raise ValueError("DATABASE_URL is required for PostgresNotificationRepository.")
        self.database_url = database_url.strip()
        try:
            import psycopg  # type: ignore
            from psycopg.rows import dict_row  # type: ignore
            from psycopg.types.json import Jsonb  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "psycopg is not installed; install psycopg[binary] to use PostgreSQL/Supabase persistence."
            ) from exc

        self._psycopg = psycopg
        self._dict_row = dict_row
        self._Jsonb = Jsonb
        self._pool = None
        try:
            from psycopg_pool import ConnectionPool  # type: ignore
            self._pool = ConnectionPool(
                conninfo=self.database_url,
                min_size=min_pool_size,
                max_size=max_pool_size,
                timeout=10.0,
                kwargs={"row_factory": self._dict_row},
            )
        except ImportError:
            self._pool = None

        try:
            self.initialize()
        except Exception:
            self.close()
            raise

    @contextmanager
    def _connect(self) -> Iterator[object]:
        """Yield a PostgreSQL connection with safe lifecycle and redacted error handling."""
        try:
            if self._pool is not None:
                with self._pool.connection() as conn:
                    yield conn
            else:
                conn = self._psycopg.connect(
                    self.database_url,
                    connect_timeout=10,
                    row_factory=self._dict_row,
                )
                try:
                    yield conn
                finally:
                    conn.close()
        except self._psycopg.Error as exc:
            raise RuntimeError(
                f"PostgreSQL database operation failed ({type(exc).__name__})."
            ) from exc

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()

    def initialize(self) -> None:
        sql_path = MIGRATIONS_DIR / "001_notifications_postgres.sql"
        ddl = sql_path.read_text(encoding="utf-8")
        with self._connect() as conn:
            with conn.transaction():
                conn.execute(ddl)
                existing = conn.execute(
                    "SELECT 1 FROM schema_migrations WHERE version = %s", ("001_notifications",)
                ).fetchone()
                if not existing:
                    conn.execute(
                        "INSERT INTO schema_migrations (version) VALUES (%s)",
                        ("001_notifications",),
                    )

    def ping(self) -> bool:
        try:
            with self._connect() as conn:
                conn.execute("SELECT 1").fetchone()
            return True
        except Exception:
            return False

    def get_preferences(self, user_id: str) -> Optional[UserNotificationPreferences]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM notification_preferences WHERE user_id = %s",
                (user_id,),
            ).fetchone()
        if not row:
            return None
        return UserNotificationPreferences(
            user_id=row["user_id"],
            hazard_types=list(row["hazard_types"]),
            districts=list(row["districts"]),
            dsds=list(row["dsds"]),
            river_basins=list(row["river_basins"]),
            preferred_language=row["preferred_language"],
            enabled_channels=list(row["enabled_channels"]),
            explicit_external_opt_in=bool(row["explicit_external_opt_in"]),
            updated_at=row["updated_at"],
        )

    def upsert_preferences(self, prefs: UserNotificationPreferences) -> UserNotificationPreferences:
        with self._connect() as conn:
            with conn.transaction():
                conn.execute(
                    """
                    INSERT INTO notification_preferences (
                        user_id, hazard_types, districts, dsds, river_basins,
                        preferred_language, enabled_channels, explicit_external_opt_in, updated_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (user_id) DO UPDATE SET
                        hazard_types = EXCLUDED.hazard_types,
                        districts = EXCLUDED.districts,
                        dsds = EXCLUDED.dsds,
                        river_basins = EXCLUDED.river_basins,
                        preferred_language = EXCLUDED.preferred_language,
                        enabled_channels = EXCLUDED.enabled_channels,
                        explicit_external_opt_in = EXCLUDED.explicit_external_opt_in,
                        updated_at = EXCLUDED.updated_at
                    """,
                    (
                        prefs.user_id,
                        self._Jsonb(prefs.hazard_types),
                        self._Jsonb(prefs.districts),
                        self._Jsonb(prefs.dsds),
                        self._Jsonb(prefs.river_basins),
                        prefs.preferred_language,
                        self._Jsonb(prefs.enabled_channels),
                        bool(prefs.explicit_external_opt_in),
                        prefs.updated_at,
                    ),
                )
        return prefs

    def create_subscription(self, sub: NotificationSubscription) -> NotificationSubscription:
        with self._connect() as conn:
            with conn.transaction():
                conn.execute(
                    """
                    INSERT INTO notification_subscriptions (
                        subscription_id, user_id, channel, hazard_types,
                        districts, river_basins, explicit_opt_in, active, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        sub.subscription_id,
                        sub.user_id,
                        sub.channel,
                        self._Jsonb(sub.hazard_types),
                        self._Jsonb(sub.districts),
                        self._Jsonb(sub.river_basins),
                        bool(sub.explicit_opt_in),
                        bool(sub.active),
                        sub.created_at,
                    ),
                )
        return sub

    def list_subscriptions(self, user_id: str) -> List[NotificationSubscription]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM notification_subscriptions WHERE user_id = %s ORDER BY created_at DESC",
                (user_id,),
            ).fetchall()
        return [
            NotificationSubscription(
                subscription_id=r["subscription_id"],
                user_id=r["user_id"],
                channel=r["channel"],
                hazard_types=list(r["hazard_types"]),
                districts=list(r["districts"]),
                river_basins=list(r["river_basins"]),
                explicit_opt_in=bool(r["explicit_opt_in"]),
                active=bool(r["active"]),
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def delete_subscription(self, user_id: str, subscription_id: str) -> bool:
        with self._connect() as conn:
            with conn.transaction():
                cur = conn.execute(
                    "DELETE FROM notification_subscriptions WHERE subscription_id = %s AND user_id = %s",
                    (subscription_id, user_id),
                )
                return cur.rowcount > 0

    def get_last_material_hash(self, user_id: str, warning_id: str) -> Optional[str]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT last_material_hash FROM notification_warning_state WHERE user_id = %s AND warning_id = %s",
                (user_id, warning_id),
            ).fetchone()
        return row["last_material_hash"] if row else None

    def has_idempotency_key(self, idempotency_key: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM notification_events WHERE idempotency_key = %s",
                (idempotency_key,),
            ).fetchone()
        return row is not None

    def save_event_and_state(self, event: NotificationEvent) -> Optional[NotificationEvent]:
        with self._connect() as conn:
            with conn.transaction():
                inserted = conn.execute(
                    """
                    INSERT INTO notification_events (
                        notification_id, user_id, idempotency_key, category, warning_id,
                        issuing_authority, hazard_type, official_warning_title, warning_level,
                        affected_areas, issued_timestamp, valid_until_timestamp,
                        original_language, original_text, original_bulletin_url,
                        retrieval_timestamp, source_provenance, verification_status,
                        warning_status, material_hash, created_at, read, read_at,
                        is_sample_fixture, emergency_hotline, delivery_records
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                    ON CONFLICT (idempotency_key) DO NOTHING
                    RETURNING notification_id
                    """,
                    (
                        event.notification_id,
                        event.user_id,
                        event.idempotency_key,
                        event.category,
                        event.warning_id,
                        event.issuing_authority,
                        event.hazard_type,
                        event.official_warning_title,
                        event.warning_level,
                        self._Jsonb(event.affected_areas),
                        event.issued_timestamp,
                        event.valid_until_timestamp,
                        event.original_language,
                        event.original_text,
                        event.original_bulletin_url,
                        event.retrieval_timestamp,
                        event.source_provenance,
                        event.verification_status,
                        event.warning_status,
                        event.material_hash,
                        event.created_at,
                        bool(event.read),
                        event.read_at,
                        bool(event.is_sample_fixture),
                        event.emergency_hotline,
                        self._Jsonb([d.to_dict() for d in event.delivery_records]),
                    ),
                ).fetchone()
                if not inserted:
                    return None
                conn.execute(
                    """
                    INSERT INTO notification_warning_state (user_id, warning_id, last_material_hash, updated_at)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (user_id, warning_id) DO UPDATE SET
                        last_material_hash = EXCLUDED.last_material_hash,
                        updated_at = EXCLUDED.updated_at
                    """,
                    (event.user_id, event.warning_id, event.material_hash, event.created_at),
                )
        return event

    @staticmethod
    def _pg_row_to_event(row: dict) -> NotificationEvent:
        deliveries = [DeliveryRecord(**d) for d in list(row["delivery_records"])]
        return NotificationEvent(
            notification_id=row["notification_id"],
            user_id=row["user_id"],
            idempotency_key=row["idempotency_key"],
            category=row["category"],
            warning_id=row["warning_id"],
            issuing_authority=row["issuing_authority"],
            hazard_type=row["hazard_type"],
            official_warning_title=row["official_warning_title"],
            warning_level=row["warning_level"],
            affected_areas=list(row["affected_areas"]),
            issued_timestamp=row["issued_timestamp"],
            valid_until_timestamp=row["valid_until_timestamp"],
            original_language=row["original_language"],
            original_text=row["original_text"],
            original_bulletin_url=row["original_bulletin_url"],
            retrieval_timestamp=row["retrieval_timestamp"],
            source_provenance=row["source_provenance"],
            verification_status=row["verification_status"],
            warning_status=row["warning_status"],
            material_hash=row["material_hash"],
            created_at=row["created_at"],
            read=bool(row["read"]),
            read_at=row["read_at"],
            is_sample_fixture=bool(row["is_sample_fixture"]),
            emergency_hotline=row["emergency_hotline"],
            delivery_records=deliveries,
        )

    def list_notifications(
        self,
        user_id: str,
        unread_only: bool = False,
        category: Optional[str] = None,
        hazard_type: Optional[str] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> List[NotificationEvent]:
        clauses = ["user_id = %s"]
        params: List[object] = [user_id]
        if unread_only:
            clauses.append("read = FALSE")
        if category:
            clauses.append("category = %s")
            params.append(category)
        if hazard_type:
            clauses.append("hazard_type = %s")
            params.append(hazard_type)
        sql = f"SELECT * FROM notification_events WHERE {' AND '.join(clauses)} ORDER BY created_at DESC"
        if limit is not None:
            sql += " LIMIT %s OFFSET %s"
            params.extend([max(1, int(limit)), max(0, int(offset))])
        with self._connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._pg_row_to_event(r) for r in rows]

    def get_unread_count(self, user_id: str) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM notification_events WHERE user_id = %s AND read = FALSE",
                (user_id,),
            ).fetchone()
        return int(row["cnt"]) if row else 0

    def mark_as_read(self, user_id: str, notification_id: str, read_at: str) -> Optional[NotificationEvent]:
        with self._connect() as conn:
            with conn.transaction():
                row = conn.execute(
                    "SELECT * FROM notification_events WHERE notification_id = %s AND user_id = %s FOR UPDATE",
                    (notification_id, user_id),
                ).fetchone()
                if not row:
                    return None
                if not row["read"]:
                    row = conn.execute(
                        """
                        UPDATE notification_events
                        SET read = TRUE, read_at = %s
                        WHERE notification_id = %s AND user_id = %s
                        RETURNING *
                        """,
                        (read_at, notification_id, user_id),
                    ).fetchone()
                return self._pg_row_to_event(row)
