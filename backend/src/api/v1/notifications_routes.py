"""
ClimateGuard AI - Notification & Preference API Routes (Day 11)
Enforces user-scoped authorization via X-User-Id (temporary development identity
guard until JWT/Supabase Auth is integrated; prevents cross-user data access).
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from backend.src.api.auth import get_authenticated_user
from backend.src.notifications.service import NotificationService

router = APIRouter(prefix="/api/v1", tags=["Notifications v1"])
_notification_service = NotificationService()


class NotificationPreferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hazard_types: List[str] = Field(default_factory=lambda: ["flood", "landslide", "severe_weather"])
    districts: List[str] = Field(default_factory=list)
    dsds: List[str] = Field(default_factory=list)
    river_basins: List[str] = Field(default_factory=list)
    preferred_language: str = Field(default="en", pattern="^(en|si|ta)$")
    enabled_channels: List[str] = Field(default_factory=lambda: ["in_app"])
    explicit_external_opt_in: bool = Field(default=False)


class SubscriptionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    channel: str = Field(default="in_app")
    hazard_types: List[str] = Field(default_factory=lambda: ["flood", "landslide"])
    districts: List[str] = Field(default_factory=list)
    river_basins: List[str] = Field(default_factory=list)
    explicit_opt_in: bool = Field(default=False)


@router.get("/notifications", summary="List User Notifications")
def list_notifications(
    unread_only: bool = Query(default=False),
    category: Optional[str] = Query(default=None),
    hazard_type: Optional[str] = Query(default=None),
    user_id: str = Depends(get_authenticated_user),
) -> Dict[str, Any]:
    items = _notification_service.list_notifications(
        user_id=user_id,
        unread_only=unread_only,
        category=category,
        hazard_type=hazard_type,
    )
    return {
        "user_id": user_id,
        "notifications": [n.to_dict() for n in items],
        "total": len(items),
        "emergency_hotline": "117 (Sri Lanka DMC)",
    }


@router.get("/notifications/unread-count", summary="Get Unread Notification Count")
def get_unread_count(
    user_id: str = Depends(get_authenticated_user),
) -> Dict[str, Any]:
    return {
        "user_id": user_id,
        "unread_count": _notification_service.get_unread_count(user_id),
    }


@router.patch("/notifications/{notification_id}/read", summary="Mark Notification as Read")
def mark_notification_read(
    notification_id: str,
    user_id: str = Depends(get_authenticated_user),
) -> Dict[str, Any]:
    updated = _notification_service.mark_as_read(user_id=user_id, notification_id=notification_id)
    if updated is None:
        raise HTTPException(status_code=404, detail="Notification not found for current user.")
    return updated.to_dict()


@router.get("/notification-preferences", summary="Get User Notification Preferences")
def get_preferences(
    user_id: str = Depends(get_authenticated_user),
) -> Dict[str, Any]:
    return _notification_service.get_preferences(user_id).to_dict()


@router.put("/notification-preferences", summary="Update User Notification Preferences")
def update_preferences(
    payload: NotificationPreferencesUpdate,
    user_id: str = Depends(get_authenticated_user),
) -> Dict[str, Any]:
    prefs = _notification_service.update_preferences(
        user_id=user_id,
        hazard_types=payload.hazard_types,
        districts=payload.districts,
        dsds=payload.dsds,
        river_basins=payload.river_basins,
        preferred_language=payload.preferred_language,
        enabled_channels=payload.enabled_channels,
        explicit_external_opt_in=payload.explicit_external_opt_in,
    )
    return prefs.to_dict()


@router.post("/notification-subscriptions", status_code=201, summary="Create Notification Subscription")
def create_subscription(
    payload: SubscriptionCreateRequest,
    user_id: str = Depends(get_authenticated_user),
) -> Dict[str, Any]:
    sub = _notification_service.create_subscription(
        user_id=user_id,
        channel=payload.channel,
        hazard_types=payload.hazard_types,
        districts=payload.districts,
        river_basins=payload.river_basins,
        explicit_opt_in=payload.explicit_opt_in,
    )
    return sub.to_dict()


@router.delete("/notification-subscriptions/{subscription_id}", summary="Delete Notification Subscription")
def delete_subscription(
    subscription_id: str,
    user_id: str = Depends(get_authenticated_user),
) -> Dict[str, Any]:
    deleted = _notification_service.delete_subscription(user_id=user_id, subscription_id=subscription_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Subscription not found for current user.")
    return {"deleted": True, "subscription_id": subscription_id}
