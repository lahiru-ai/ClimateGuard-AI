"""
ClimateGuard AI - Multilingual Assistant Service (Day 12)
Coordinates language detection, prompt-injection defense, grounded context
retrieval, local LLM invocation (Ollama, configurable via OLLAMA_MODEL), and honest trilingual
FAQ/context fallback when the local LLM is unavailable.

Conversation persistence note: Conversations are stored in-memory per
conversation_id (no sensitive personal data stored) for prototype demonstration.
"""

from datetime import datetime
import json
import uuid
from typing import Any, Dict, List, Optional

from backend.src.assistant.context_retriever import AssistantContextRetriever
from backend.src.assistant.language import (
    UNCERTAIN_LANGUAGE_PROMPT,
    detect_language,
)
from backend.src.assistant.llm_provider import (
    LLMProvider,
    LLMProviderTimeoutError,
    LLMProviderUnavailableError,
    OllamaLLMProvider,
)
from backend.src.assistant.safety import (
    DISCLAIMERS_BY_LANG,
    SAFETY_REFUSAL_BY_LANG,
    SYSTEM_SAFETY_PROMPT,
    detect_prompt_injection,
)
from backend.src.data.open_meteo_collector import COLOMBO_TZ


SUGGESTED_QUESTIONS = [
    "What is the current flood risk information for the study area?",
    "Explain the difference between a flood risk assessment and an official flood warning.",
    "What should I do during heavy rainfall?",
    "Explain landslide risk factors in Sinhala.",
    "How can I understand an official warning?",
    "What data sources does ClimateGuard AI use?",
]


class AssistantService:
    """Grounded, safety-enforced multilingual assistant service."""

    def __init__(
        self,
        provider: Optional[LLMProvider] = None,
        retriever: Optional[AssistantContextRetriever] = None,
    ):
        self.provider: LLMProvider = provider or OllamaLLMProvider()
        self.retriever = retriever or AssistantContextRetriever()
        # In-memory conversation store: conversation_id -> {"language": str, "messages": List[dict]}
        self._conversations: Dict[str, Dict[str, Any]] = {}

    def get_health(self) -> Dict[str, Any]:
        h = self.provider.check_health()
        return {
            "provider_name": h.provider_name,
            "model_name": h.model_name,
            "llm_available": h.available,
            "fallback_mode_ready": True,
            "detail": h.detail,
            "supported_languages": ["en", "si", "ta"],
        }

    def get_suggestions(self) -> List[str]:
        return list(SUGGESTED_QUESTIONS)

    def _build_grounded_fallback(
        self,
        message: str,
        lang: str,
        context: Dict[str, Any],
        reason_status: str,
    ) -> str:
        """
        Provide an honest, grounded response from verified context when the local LLM
        is unavailable or timed out. Never pretends an AI completion was generated.
        """
        low = (message or "").lower()
        warn_count = context["official_warnings"]["summary"]["total_records"]
        missing = ", ".join(context["data_availability"]["missing_datasets"])

        if lang == "si":
            prefix = "[සටහන: දේශීය LLM (Ollama) දැනට ලබා ගත නොහැකි බැවින් සත්‍යාපිත පද්ධති තොරතුරු මත පදනම්ව පිළිතුරු සපයනු ලැබේ.]\n\n"
            if "නාය" in message or "landslide" in low:
                body = (
                    "නායයෑම් අවදානම් සාධක: බෑවුම් කෝණය, පැය 24 සහ පැය 72 වර්ෂාපතනය, පසේ තෙතමනය, භූ විද්‍යාව සහ භූමි පරිභෝජනය. "
                    "NBRO වර්ෂාපතන විමර්ශන සීමා: පැය 24 තුළ >75 mm (මට්ටම 1), >100 mm (මට්ටම 2), >150 mm හෝ පැය 1 තුළ >75 mm (මට්ටම 3). "
                    f"දැනට දේශීයව ගබඩා කර ඇති නිල අනතුරු ඇඟවීම් ගණන: {warn_count}. අතුරුදහන් දත්ත: {missing}."
                )
            else:
                body = (
                    f"කළු ගඟ අධ්‍යයන කලාපය (දළ AOI) සඳහා දැනට දේශීයව සත්‍යාපිත නිල අනතුරු ඇඟවීම් {warn_count} ක් ඇත. "
                    f"තවමත් බාගත කර නොමැති දත්ත: {missing}. "
                    "නිල හදිසි උපදෙස් සඳහා DMC හදිසි ඇමතුම් අංක 117, NBRO, හෝ කාලගුණ විද්‍යා දෙපාර්තමේන්තුව අමතන්න."
                )
            return prefix + body

        if lang == "ta":
            prefix = "[குறிப்பு: உள்ளூர் LLM (Ollama) தற்போது கிடைக்காததால் சரிபார்க்கப்பட்ட முறைமை தகவல்களின் அடிப்படையில் பதில் வழங்கப்படுகிறது.]\n\n"
            body = (
                f"களு கங்கை ஆய்வுப் பகுதிக்கு தற்போது உள்ளூரில் சேமிக்கப்பட்ட உத்தியோகபூர்வ எச்சரிக்கைகள்: {warn_count}. "
                f"தற்போது கிடைக்காத தரவுகள்: {missing}. "
                "மண்சரிவு/வெள்ளம் தொடர்பான உத்தியோகபூர்வ அறிவிப்புகளுக்கு DMC அவசர எண் 117, NBRO அல்லது வளிமண்டலவியல் திணைக்களத்தைத் தொடர்பு கொள்ளவும்."
            )
            return prefix + body

        # English grounded fallback
        prefix = (
            f"[Notice ({reason_status}): Local LLM (Ollama) is currently unavailable, "
            "so this response is generated strictly from verified platform records and FAQs rather than an AI model.]\n\n"
        )
        if "difference" in low or "official" in low and "assessment" in low:
            body = (
                "• ClimateGuard AI Prototype Assessment: Experimental, uncalibrated heuristic indices computed from available inputs, "
                "with explicit Evidence Quality and Uncertainty. It is NOT an official warning or probability.\n"
                "• Official Government Warning: Issued by Sri Lankan authorities (DMC, NBRO, Department of Meteorology, Department of Irrigation) "
                "with official reference numbers, validity windows, and source links. Always follow official authority directives (DMC Hotline: 117)."
            )
        elif "heavy rainfall" in low or "what should i do" in low or "safety" in low:
            body = (
                "During heavy rainfall in Sri Lanka: monitor official bulletins from DMC (Hotline: 117), NBRO, and the Department of Meteorology; "
                "watch for signs of slope instability (ground cracks, tilting trees, muddy springs) if near steep slopes; "
                "avoid crossing flooded roads or swollen riverbanks; and follow official evacuation orders from local authorities."
            )
        elif "data source" in low or "sources" in low:
            body = (
                "Documented sources include Open-Meteo NWP estimates, Copernicus DEM GLO-30 (not yet downloaded locally), "
                "CHIRPS / NASA GPM IMERG / ERA5 (not yet downloaded locally), NBRO rainfall reference criteria, "
                "Irrigation Department gauge thresholds, and official DMC/NBRO/Met Dept portals. "
                f"Currently missing local datasets: {missing}."
            )
        else:
            body = (
                f"Study area: Selected areas of the Kalu Ganga Basin (unverified schematic AOI). "
                f"Verified official warnings stored locally: {warn_count}. "
                f"Unavailable local datasets: {missing}. "
                "For live official flood/landslide warnings or emergencies, consult DMC (Hotline: 117), NBRO, Met Dept, or Irrigation Dept."
            )
        return prefix + body

    def chat(
        self,
        message: str,
        preferred_language: Optional[str] = None,
        conversation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Process a multilingual chat turn with safety rules and grounded context."""
        conv_id = (conversation_id or str(uuid.uuid4())).strip()
        conv = self._conversations.setdefault(conv_id, {"language": None, "messages": []})

        lang_res = detect_language(
            message,
            preferred_language=preferred_language,
            conversation_language=conv.get("language"),
        )
        if not lang_res.confident:
            return {
                "conversation_id": conv_id,
                "assistant_message": UNCERTAIN_LANGUAGE_PROMPT,
                "detected_language": "en",
                "language_confident": False,
                "sources_used": [],
                "data_availability": {},
                "disclaimer": DISCLAIMERS_BY_LANG["en"],
                "provider_status": "clarification_needed",
                "timestamp": datetime.now(COLOMBO_TZ).isoformat(),
            }

        lang = lang_res.language
        conv["language"] = lang

        context = self.retriever.retrieve_context()

        # Prompt-injection & safety guard
        injected, _ = detect_prompt_injection(message)
        if injected:
            refusal = SAFETY_REFUSAL_BY_LANG[lang]
            conv["messages"].append({"role": "user", "content": message})
            conv["messages"].append({"role": "assistant", "content": refusal})
            return {
                "conversation_id": conv_id,
                "assistant_message": refusal,
                "detected_language": lang,
                "language_confident": True,
                "sources_used": context["sources_used"],
                "data_availability": context["data_availability"],
                "disclaimer": DISCLAIMERS_BY_LANG[lang],
                "provider_status": "safety_guard_triggered",
                "timestamp": datetime.now(COLOMBO_TZ).isoformat(),
            }

        # Build compact grounded system prompt
        lang_instruction = {
            "en": "Respond in clear, natural English.",
            "si": "Respond in natural, accurate Sinhala (සිංහල). Preserve official agency names/links.",
            "ta": "Respond in natural, accurate Tamil (தமிழ்). Preserve official agency names/links.",
        }[lang]

        system_prompt = (
            f"{SYSTEM_SAFETY_PROMPT}\n\n"
            f"Language Requirement: {lang_instruction}\n\n"
            f"Verified Platform Context (JSON):\n{json.dumps(context, ensure_ascii=False)}"
        )

        history_window = conv["messages"][-6:] + [{"role": "user", "content": message}]
        provider_status = "llm_ok"
        try:
            reply = self.provider.generate(system_prompt=system_prompt, messages=history_window)
        except LLMProviderTimeoutError:
            provider_status = "timeout_fallback"
            reply = self._build_grounded_fallback(message, lang, context, reason_status="timeout_fallback")
        except LLMProviderUnavailableError:
            provider_status = "fallback_no_llm"
            reply = self._build_grounded_fallback(message, lang, context, reason_status="fallback_no_llm")

        conv["messages"].append({"role": "user", "content": message})
        conv["messages"].append({"role": "assistant", "content": reply})

        return {
            "conversation_id": conv_id,
            "assistant_message": reply,
            "detected_language": lang,
            "language_confident": True,
            "sources_used": context["sources_used"],
            "data_availability": context["data_availability"],
            "disclaimer": DISCLAIMERS_BY_LANG[lang],
            "provider_status": provider_status,
            "timestamp": datetime.now(COLOMBO_TZ).isoformat(),
        }
