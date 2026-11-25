"""
ClimateGuard AI - Multilingual AI Assistant API Routes (Day 12)
Exposes /api/v1/assistant/chat, /health, and /suggestions.
"""

from typing import Any, Dict, List, Literal, Optional
from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.src.assistant.service import AssistantService

router = APIRouter(prefix="/api/v1/assistant", tags=["AI Assistant v1"])
_assistant_service = AssistantService()


class AssistantChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(..., min_length=1, max_length=1500, description="User question (1-1500 chars).")
    preferred_language: Optional[Literal["auto", "en", "si", "ta"]] = Field(
        default="auto",
        description="Language preference ('auto', 'en', 'si', 'ta').",
    )
    conversation_id: Optional[str] = Field(default=None, max_length=64)

    @field_validator("message")
    @classmethod
    def strip_non_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("message must not be blank.")
        return cleaned


class AssistantChatResponse(BaseModel):
    conversation_id: str
    assistant_message: str
    detected_language: str
    language_confident: bool
    sources_used: List[Dict[str, Any]]
    data_availability: Dict[str, Any]
    disclaimer: str
    provider_status: str
    timestamp: str


@router.get("/health", summary="AI Assistant & Local LLM Health")
async def get_assistant_health() -> Dict[str, Any]:
    return _assistant_service.get_health()


@router.get("/suggestions", summary="Suggested Assistant Questions")
async def get_assistant_suggestions() -> Dict[str, List[str]]:
    return {"suggestions": _assistant_service.get_suggestions()}


@router.post("/chat", response_model=AssistantChatResponse, summary="Chat with Multilingual Assistant")
async def chat_with_assistant(payload: AssistantChatRequest) -> AssistantChatResponse:
    pref = None if payload.preferred_language in (None, "auto") else payload.preferred_language
    res = _assistant_service.chat(
        message=payload.message,
        preferred_language=pref,
        conversation_id=payload.conversation_id,
    )
    return AssistantChatResponse(**res)
