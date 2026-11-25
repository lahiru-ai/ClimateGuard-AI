"""
ClimateGuard AI - Multilingual Language Detection & Consistency (Day 12)
Supports English (en), Sinhala (si: U+0D80-U+0DFF), and Tamil (ta: U+0B80-U+0BFF).
"""

from dataclasses import dataclass
import re
from typing import Optional


SUPPORTED_LANGUAGES = {"en", "si", "ta"}


@dataclass(frozen=True)
class LanguageDetectionResult:
    language: str  # en | si | ta
    confident: bool
    reason: str


def detect_language(
    text: str,
    preferred_language: Optional[str] = None,
    conversation_language: Optional[str] = None,
) -> LanguageDetectionResult:
    """
    Determine response language honoring manual selection first, then explicit
    request phrases, then Unicode script counts, then conversation history.
    """
    if preferred_language and preferred_language.strip().lower() in SUPPORTED_LANGUAGES:
        lang = preferred_language.strip().lower()
        return LanguageDetectionResult(language=lang, confident=True, reason="manual_selection")

    cleaned = (text or "").strip()
    low = cleaned.lower()

    # Check explicit language request phrases
    if re.search(r"\b(in sinhala|sinhala)\b", low):
        return LanguageDetectionResult(language="si", confident=True, reason="explicit_request_si")
    if re.search(r"\b(in tamil|tamil)\b", low):
        return LanguageDetectionResult(language="ta", confident=True, reason="explicit_request_ta")
    if re.search(r"\b(in english)\b", low):
        return LanguageDetectionResult(language="en", confident=True, reason="explicit_request_en")

    si_chars = sum(1 for ch in cleaned if "\u0D80" <= ch <= "\u0DFF")
    ta_chars = sum(1 for ch in cleaned if "\u0B80" <= ch <= "\u0BFF")
    en_chars = sum(1 for ch in cleaned if ("a" <= ch.lower() <= "z"))

    if si_chars > 0 and si_chars >= ta_chars:
        return LanguageDetectionResult(language="si", confident=True, reason="unicode_sinhala_script")
    if ta_chars > 0 and ta_chars > si_chars:
        return LanguageDetectionResult(language="ta", confident=True, reason="unicode_tamil_script")
    if en_chars >= 2:
        return LanguageDetectionResult(language="en", confident=True, reason="latin_english_script")

    if conversation_language in SUPPORTED_LANGUAGES:
        return LanguageDetectionResult(
            language=conversation_language,
            confident=True,
            reason="conversation_consistency",
        )

    return LanguageDetectionResult(language="en", confident=False, reason="uncertain_script")


UNCERTAIN_LANGUAGE_PROMPT = (
    "I could not reliably detect your preferred language. "
    "Please select a language or reply in English, සිංහල (Sinhala), or தமிழ் (Tamil)."
)
