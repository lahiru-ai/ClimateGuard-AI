"""
ClimateGuard AI - Notification, Preference, Subscription & Delivery Models (Day 11)
Strictly separates notification generation from channel delivery and enforces
explicit user opt-in for external channels.
"""

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Dict, List, Optional


class NotificationCategory(str, Enum):
    FLOOD_WARNING = "flood_warning"
    LANDSLIDE_WARNING = "landslide_warning"
    SEVERE_WEATHER_ADVISORY = "severe_weather_advisory"
    WARNING_UPDATE = "warning_update"
    WARNING_WITHDRAWAL = "warning_withdrawal"
    WARNING_EXPIRATION = "warning_expiration"


class NotificationChannel(str, Enum):
    IN_APP = "in_app"
    EMAIL = "email"
    WEB_PUSH = "web_push"
    WHATSAPP = "whatsapp"


class DeliveryStatus(str, Enum):
    PENDING = "pending"
    DELIVERED = "delivered"
    FAILED = "failed"
    SKIPPED_UNCONFIGURED = "skipped_unconfigured"
    SKIPPED_NO_CONSENT = "skipped_no_consent"
    BLOCKED_SAFETY_GUARD = "blocked_safety_guard"


@dataclass
class DeliveryRecord:
    """Tracks delivery outcome for a single channel attempt."""
    delivery_id: str
    channel: str
    status: str
    attempted_at: str
    provider_confirmed: bool
    detail: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class UserNotificationPreferences:
    """Per-user notification preferences with safe defaults (no silent external opt-in)."""
    user_id: str
    hazard_types: List[str] = field(default_factory=lambda: ["flood", "landslide", "severe_weather"])
    districts: List[str] = field(default_factory=list)
    dsds: List[str] = field(default_factory=list)
    river_basins: List[str] = field(default_factory=list)
    preferred_language: str = "en"  # en | si | ta
    enabled_channels: List[str] = field(default_factory=lambda: [NotificationChannel.IN_APP.value])
    explicit_external_opt_in: bool = False
    updated_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class NotificationSubscription:
    """Explicit user subscription to a hazard/region/channel combination."""
    subscription_id: str
    user_id: str
    channel: str
    hazard_types: List[str]
    districts: List[str]
    river_basins: List[str]
    explicit_opt_in: bool
    active: bool
    created_at: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class NotificationEvent:
    """
    In-app / deliverable notification derived ONLY from verified official bulletins.
    Preserves original language, issuing authority, validity, and bulletin link.
    """
    notification_id: str
    user_id: str
    idempotency_key: str
    category: str
    warning_id: str
    issuing_authority: str
    hazard_type: str
    official_warning_title: str
    warning_level: Optional[str]
    affected_areas: List[str]
    issued_timestamp: str
    valid_until_timestamp: Optional[str]
    original_language: str
    original_text: Optional[str]
    original_bulletin_url: str
    retrieval_timestamp: str
    source_provenance: str
    verification_status: str
    warning_status: str  # active | expired | withdrawn | unknown
    material_hash: str
    created_at: str
    read: bool = False
    read_at: Optional[str] = None
    is_sample_fixture: bool = False
    emergency_hotline: str = "117 (Sri Lanka DMC)"
    delivery_records: List[DeliveryRecord] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["delivery_records"] = [r.to_dict() for r in self.delivery_records]
        return d
