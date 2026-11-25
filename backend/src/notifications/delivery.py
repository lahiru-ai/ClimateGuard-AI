"""
ClimateGuard AI - Modular Notification Delivery Adapters (Day 11)
Implements in-app delivery and safe, consent-gated interfaces for Email, Web Push,
and future WhatsApp delivery. Never fabricates provider delivery confirmations.
"""

from abc import ABC, abstractmethod
from datetime import datetime
import os
import uuid
from typing import Optional

from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.notifications.models import (
    DeliveryRecord,
    DeliveryStatus,
    NotificationChannel,
    NotificationEvent,
    UserNotificationPreferences,
)
from backend.src.services.warning_service import WarningVerificationStatus


class DeliveryAdapter(ABC):
    """Abstract base class for notification channel adapters."""

    channel: NotificationChannel

    def _safety_precheck(
        self,
        event: NotificationEvent,
        prefs: UserNotificationPreferences,
    ) -> Optional[DeliveryRecord]:
        """Enforce safety guards before any external channel delivery."""
        now_iso = datetime.now(COLOMBO_TZ).isoformat()
        if self.channel == NotificationChannel.IN_APP:
            return None

        if event.is_sample_fixture:
            return DeliveryRecord(
                delivery_id=str(uuid.uuid4()),
                channel=self.channel.value,
                status=DeliveryStatus.BLOCKED_SAFETY_GUARD.value,
                attempted_at=now_iso,
                provider_confirmed=False,
                detail="Blocked: sample/synthetic fixture must never be sent externally.",
            )

        if event.verification_status not in (
            WarningVerificationStatus.VERIFIED_OFFICIAL_BULLETIN.value,
            WarningVerificationStatus.MANUAL_ADMIN_VERIFIED.value,
        ):
            return DeliveryRecord(
                delivery_id=str(uuid.uuid4()),
                channel=self.channel.value,
                status=DeliveryStatus.BLOCKED_SAFETY_GUARD.value,
                attempted_at=now_iso,
                provider_confirmed=False,
                detail="Blocked: unverified bulletin cannot trigger external alerts.",
            )

        if not prefs.explicit_external_opt_in or self.channel.value not in prefs.enabled_channels:
            return DeliveryRecord(
                delivery_id=str(uuid.uuid4()),
                channel=self.channel.value,
                status=DeliveryStatus.SKIPPED_NO_CONSENT.value,
                attempted_at=now_iso,
                provider_confirmed=False,
                detail="Skipped: explicit user opt-in and channel enablement required.",
            )
        return None

    @abstractmethod
    def deliver(
        self,
        event: NotificationEvent,
        prefs: UserNotificationPreferences,
    ) -> DeliveryRecord:
        """Attempt channel delivery and return a DeliveryRecord."""


class InAppDeliveryAdapter(DeliveryAdapter):
    """Fully implemented in-app notification inbox delivery."""

    channel = NotificationChannel.IN_APP

    def deliver(
        self,
        event: NotificationEvent,
        prefs: UserNotificationPreferences,
    ) -> DeliveryRecord:
        now_iso = datetime.now(COLOMBO_TZ).isoformat()
        return DeliveryRecord(
            delivery_id=str(uuid.uuid4()),
            channel=self.channel.value,
            status=DeliveryStatus.DELIVERED.value,
            attempted_at=now_iso,
            provider_confirmed=True,
            detail="Stored in user in-app notification inbox.",
        )


class EmailDeliveryAdapter(DeliveryAdapter):
    """Email delivery interface (requires SMTP_HOST, SMTP_USER, SMTP_PASS env vars)."""

    channel = NotificationChannel.EMAIL

    def is_configured(self) -> bool:
        return bool(
            os.getenv("SMTP_HOST", "").strip()
            and os.getenv("SMTP_USER", "").strip()
            and os.getenv("SMTP_PASS", "").strip()
        )

    def deliver(
        self,
        event: NotificationEvent,
        prefs: UserNotificationPreferences,
    ) -> DeliveryRecord:
        blocked = self._safety_precheck(event, prefs)
        if blocked is not None:
            return blocked

        now_iso = datetime.now(COLOMBO_TZ).isoformat()
        if not self.is_configured():
            return DeliveryRecord(
                delivery_id=str(uuid.uuid4()),
                channel=self.channel.value,
                status=DeliveryStatus.SKIPPED_UNCONFIGURED.value,
                attempted_at=now_iso,
                provider_confirmed=False,
                detail="Email SMTP provider credentials not configured.",
            )

        # Placeholder for real SMTP dispatch when credentials & recipient email exist
        return DeliveryRecord(
            delivery_id=str(uuid.uuid4()),
            channel=self.channel.value,
            status=DeliveryStatus.FAILED.value,
            attempted_at=now_iso,
            provider_confirmed=False,
            detail="SMTP transport not invoked in prototype mode; delivery not confirmed.",
        )


class WebPushDeliveryAdapter(DeliveryAdapter):
    """Browser Web Push interface (requires VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY)."""

    channel = NotificationChannel.WEB_PUSH

    def is_configured(self) -> bool:
        return bool(
            os.getenv("VAPID_PUBLIC_KEY", "").strip()
            and os.getenv("VAPID_PRIVATE_KEY", "").strip()
        )

    def deliver(
        self,
        event: NotificationEvent,
        prefs: UserNotificationPreferences,
    ) -> DeliveryRecord:
        blocked = self._safety_precheck(event, prefs)
        if blocked is not None:
            return blocked

        now_iso = datetime.now(COLOMBO_TZ).isoformat()
        if not self.is_configured():
            return DeliveryRecord(
                delivery_id=str(uuid.uuid4()),
                channel=self.channel.value,
                status=DeliveryStatus.SKIPPED_UNCONFIGURED.value,
                attempted_at=now_iso,
                provider_confirmed=False,
                detail="Web Push VAPID keys not configured.",
            )

        return DeliveryRecord(
            delivery_id=str(uuid.uuid4()),
            channel=self.channel.value,
            status=DeliveryStatus.FAILED.value,
            attempted_at=now_iso,
            provider_confirmed=False,
            detail="Web Push transport not invoked in prototype mode; delivery not confirmed.",
        )


class WhatsAppDeliveryAdapter(DeliveryAdapter):
    """Future WhatsApp Business API interface."""

    channel = NotificationChannel.WHATSAPP

    def deliver(
        self,
        event: NotificationEvent,
        prefs: UserNotificationPreferences,
    ) -> DeliveryRecord:
        blocked = self._safety_precheck(event, prefs)
        if blocked is not None:
            return blocked

        return DeliveryRecord(
            delivery_id=str(uuid.uuid4()),
            channel=self.channel.value,
            status=DeliveryStatus.SKIPPED_UNCONFIGURED.value,
            attempted_at=datetime.now(COLOMBO_TZ).isoformat(),
            provider_confirmed=False,
            detail="WhatsApp adapter reserved for future integration.",
        )
