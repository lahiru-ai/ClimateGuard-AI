"""
ClimateGuard AI - Notification Generation, Subscription & Inbox Service (Day 11)
Separates notification generation (from verified OfficialWarningRecord only)
from channel delivery, enforces idempotency keys, and isolates per-user state.
"""

from datetime import datetime
import hashlib
import json
import uuid
from typing import Any, Dict, List, Optional

from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.notifications.delivery import (
    DeliveryAdapter,
    EmailDeliveryAdapter,
    InAppDeliveryAdapter,
    WebPushDeliveryAdapter,
    WhatsAppDeliveryAdapter,
)
from backend.src.notifications.models import (
    NotificationCategory,
    NotificationChannel,
    NotificationEvent,
    NotificationSubscription,
    UserNotificationPreferences,
)
from backend.src.services.warning_service import (
    OfficialWarningRecord,
    OfficialWarningStatus,
)


class NotificationSafetyError(ValueError):
    """Raised when attempting to generate an official notification from prototype/unverified data."""


class NotificationService:
    """Manages user preferences, subscriptions, idempotent generation, and delivery."""

    VALID_CHANNELS = {c.value for c in NotificationChannel}
    VALID_LANGUAGES = {"en", "si", "ta"}

    def __init__(self, adapters: Optional[Dict[str, DeliveryAdapter]] = None):
        self._preferences: Dict[str, UserNotificationPreferences] = {}
        self._subscriptions: Dict[str, List[NotificationSubscription]] = {}
        self._notifications: Dict[str, List[NotificationEvent]] = {}
        self._seen_idempotency_keys: set[str] = set()
        self._last_material_hash: Dict[str, str] = {}  # (user_id:warning_id) -> material_hash

        self._adapters: Dict[str, DeliveryAdapter] = adapters or {
            NotificationChannel.IN_APP.value: InAppDeliveryAdapter(),
            NotificationChannel.EMAIL.value: EmailDeliveryAdapter(),
            NotificationChannel.WEB_PUSH.value: WebPushDeliveryAdapter(),
            NotificationChannel.WHATSAPP.value: WhatsAppDeliveryAdapter(),
        }

    # --- Preferences ---

    def get_preferences(self, user_id: str) -> UserNotificationPreferences:
        if user_id not in self._preferences:
            self._preferences[user_id] = UserNotificationPreferences(
                user_id=user_id,
                updated_at=datetime.now(COLOMBO_TZ).isoformat(),
            )
        return self._preferences[user_id]

    def update_preferences(
        self,
        user_id: str,
        hazard_types: List[str],
        districts: List[str],
        dsds: List[str],
        river_basins: List[str],
        preferred_language: str,
        enabled_channels: List[str],
        explicit_external_opt_in: bool,
    ) -> UserNotificationPreferences:
        if preferred_language not in self.VALID_LANGUAGES:
            raise ValueError(f"Unsupported language '{preferred_language}'.")
        for ch in enabled_channels:
            if ch not in self.VALID_CHANNELS:
                raise ValueError(f"Unsupported notification channel '{ch}'.")

        external_channels = [c for c in enabled_channels if c != NotificationChannel.IN_APP.value]
        if external_channels and not explicit_external_opt_in:
            raise ValueError(
                "Explicit opt-in (explicit_external_opt_in=True) is required before enabling external channels."
            )

        prefs = UserNotificationPreferences(
            user_id=user_id,
            hazard_types=list(hazard_types),
            districts=list(districts),
            dsds=list(dsds),
            river_basins=list(river_basins),
            preferred_language=preferred_language,
            enabled_channels=list(enabled_channels) or [NotificationChannel.IN_APP.value],
            explicit_external_opt_in=explicit_external_opt_in,
            updated_at=datetime.now(COLOMBO_TZ).isoformat(),
        )
        self._preferences[user_id] = prefs
        return prefs

    # --- Subscriptions ---

    def create_subscription(
        self,
        user_id: str,
        channel: str,
        hazard_types: List[str],
        districts: List[str],
        river_basins: List[str],
        explicit_opt_in: bool,
    ) -> NotificationSubscription:
        if channel not in self.VALID_CHANNELS:
            raise ValueError(f"Unsupported notification channel '{channel}'.")
        if channel != NotificationChannel.IN_APP.value and not explicit_opt_in:
            raise ValueError("External channel subscriptions require explicit_opt_in=True.")

        sub = NotificationSubscription(
            subscription_id=str(uuid.uuid4()),
            user_id=user_id,
            channel=channel,
            hazard_types=list(hazard_types),
            districts=list(districts),
            river_basins=list(river_basins),
            explicit_opt_in=explicit_opt_in,
            active=True,
            created_at=datetime.now(COLOMBO_TZ).isoformat(),
        )
        self._subscriptions.setdefault(user_id, []).append(sub)
        return sub

    def list_subscriptions(self, user_id: str) -> List[NotificationSubscription]:
        return list(self._subscriptions.get(user_id, []))

    def delete_subscription(self, user_id: str, subscription_id: str) -> bool:
        subs = self._subscriptions.get(user_id, [])
        for idx, sub in enumerate(subs):
            if sub.subscription_id == subscription_id:
                subs.pop(idx)
                return True
        return False

    # --- Generation & Delivery ---

    def _compute_material_hash(self, warning: OfficialWarningRecord) -> str:
        material = {
            "title": warning.official_warning_title,
            "level": warning.warning_level,
            "districts": sorted(warning.affected_districts),
            "dsds": sorted(warning.affected_dsds),
            "basins": sorted(warning.affected_river_basins),
            "valid_until": warning.valid_until_timestamp,
            "status": warning.status,
            "original_text": warning.original_text,
        }
        return hashlib.sha256(json.dumps(material, sort_keys=True).encode("utf-8")).hexdigest()

    def _category_for_warning(
        self,
        warning: OfficialWarningRecord,
        is_material_update: bool,
    ) -> str:
        if warning.status == OfficialWarningStatus.WITHDRAWN.value:
            return NotificationCategory.WARNING_WITHDRAWAL.value
        if warning.status == OfficialWarningStatus.EXPIRED.value:
            return NotificationCategory.WARNING_EXPIRATION.value
        if is_material_update:
            return NotificationCategory.WARNING_UPDATE.value
        if warning.hazard_type == "flood":
            return NotificationCategory.FLOOD_WARNING.value
        if warning.hazard_type == "landslide":
            return NotificationCategory.LANDSLIDE_WARNING.value
        return NotificationCategory.SEVERE_WEATHER_ADVISORY.value

    def process_official_warning(
        self,
        user_id: str,
        warning: Any,
    ) -> Optional[NotificationEvent]:
        """
        Evaluate a verified OfficialWarningRecord against user preferences,
        generate an idempotent NotificationEvent (if new/updated/withdrawn/expired),
        and dispatch via enabled channels.

        Strictly rejects non-OfficialWarningRecord objects (such as prototype risk assessments).
        """
        if not isinstance(warning, OfficialWarningRecord):
            raise NotificationSafetyError(
                "Only verified OfficialWarningRecord instances can generate official warning notifications; "
                "prototype assessments are prohibited."
            )

        prefs = self.get_preferences(user_id)
        if prefs.hazard_types and warning.hazard_type not in prefs.hazard_types:
            return None

        if prefs.districts and warning.affected_districts:
            if not set(d.lower() for d in prefs.districts).intersection(
                d.lower() for d in warning.affected_districts
            ):
                return None

        user_warn_key = f"{user_id}:{warning.warning_id}"
        mat_hash = self._compute_material_hash(warning)
        prev_hash = self._last_material_hash.get(user_warn_key)

        if prev_hash == mat_hash:
            # Duplicate / unchanged source event
            return None

        is_update = prev_hash is not None and warning.status == OfficialWarningStatus.ACTIVE.value
        category = self._category_for_warning(warning, is_material_update=is_update)

        idem_raw = f"{user_id}:{warning.warning_id}:{category}:{mat_hash}"
        idem_key = hashlib.sha256(idem_raw.encode("utf-8")).hexdigest()
        if idem_key in self._seen_idempotency_keys:
            return None

        affected = (
            list(warning.affected_river_basins)
            + list(warning.affected_districts)
            + list(warning.affected_dsds)
        )

        event = NotificationEvent(
            notification_id=str(uuid.uuid4()),
            user_id=user_id,
            idempotency_key=idem_key,
            category=category,
            warning_id=warning.warning_id,
            issuing_authority=warning.issuing_authority,
            hazard_type=warning.hazard_type,
            official_warning_title=warning.official_warning_title,
            warning_level=warning.warning_level,
            affected_areas=affected,
            issued_timestamp=warning.issued_timestamp,
            valid_until_timestamp=warning.valid_until_timestamp,
            original_language=warning.original_language,
            original_text=warning.original_text,
            original_bulletin_url=warning.original_bulletin_url,
            retrieval_timestamp=warning.retrieval_timestamp,
            source_provenance=warning.source_provenance,
            verification_status=warning.verification_status,
            warning_status=warning.status,
            material_hash=mat_hash,
            created_at=datetime.now(COLOMBO_TZ).isoformat(),
            is_sample_fixture=warning.is_sample_fixture,
        )

        # Deliver on user's enabled channels
        for ch in prefs.enabled_channels:
            adapter = self._adapters.get(ch)
            if adapter is not None:
                rec = adapter.deliver(event, prefs)
                event.delivery_records.append(rec)

        self._seen_idempotency_keys.add(idem_key)
        self._last_material_hash[user_warn_key] = mat_hash
        self._notifications.setdefault(user_id, []).insert(0, event)
        return event

    # --- Inbox Queries ---

    def list_notifications(
        self,
        user_id: str,
        unread_only: bool = False,
        category: Optional[str] = None,
        hazard_type: Optional[str] = None,
    ) -> List[NotificationEvent]:
        items = self._notifications.get(user_id, [])
        out: List[NotificationEvent] = []
        for n in items:
            if unread_only and n.read:
                continue
            if category and n.category != category:
                continue
            if hazard_type and n.hazard_type != hazard_type:
                continue
            out.append(n)
        return out

    def get_unread_count(self, user_id: str) -> int:
        return sum(1 for n in self._notifications.get(user_id, []) if not n.read)

    def mark_as_read(self, user_id: str, notification_id: str) -> Optional[NotificationEvent]:
        for n in self._notifications.get(user_id, []):
            if n.notification_id == notification_id:
                if not n.read:
                    n.read = True
                    n.read_at = datetime.now(COLOMBO_TZ).isoformat()
                return n
        return None
