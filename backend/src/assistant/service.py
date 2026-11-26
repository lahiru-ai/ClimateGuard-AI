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
    CONCISE_STYLE_PROMPT,
    DISCLAIMERS_BY_LANG,
    SAFETY_REFUSAL_BY_LANG,
    SYSTEM_SAFETY_PROMPT,
    TERMINOLOGY_GLOSSARY,
    classify_safety_topic,
    detect_prompt_injection,
    get_reviewed_safety_guidance,
    validate_llm_safety_output,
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
        safety_topic = classify_safety_topic(message)
        reviewed_guidance = get_reviewed_safety_guidance(safety_topic, lang) if safety_topic else None

        if lang == "si":
            prefix = "[සටහන: දේශීය LLM (Ollama) දැනට ලබා ගත නොහැකි බැවින් සත්‍යාපිත පද්ධති තොරතුරු මත පදනම්ව පිළිතුරු සපයනු ලැබේ.]\n\n"
            if reviewed_guidance:
                body = f"{reviewed_guidance}\n\nදේශීයව ගබඩා කර ඇති නිල අනතුරු ඇඟවීම් ගණන: {warn_count}."
            elif "නාය" in message or "landslide" in low:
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
            if reviewed_guidance:
                body = f"{reviewed_guidance}\n\nஉள்ளூரில் சேமிக்கப்பட்ட உத்தியோகபூர்வ எச்சரிக்கைகள்: {warn_count}."
            else:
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
        if reviewed_guidance:
            body = f"{reviewed_guidance}\n\nVerified official warnings stored locally: {warn_count}."
        elif "difference" in low or "official" in low and "assessment" in low:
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

    @staticmethod
    def _trim_truncated_reply(text: str) -> str:
        """Trim a cut-off completion back to the last complete sentence or line."""
        cleaned = (text or "").strip()
        if not cleaned:
            return cleaned
        if cleaned[-1] in ".!?)]":
            return cleaned
        last_punct = max(cleaned.rfind("."), cleaned.rfind("!"), cleaned.rfind("?"), cleaned.rfind("\n"))
        if last_punct > 15:
            return cleaned[: last_punct + 1].strip()
        return cleaned

    @staticmethod
    def _truncation_notice(lang: str) -> str:
        return {
            "si": "\n\n[සටහන: ප්‍රතිචාරය දිගු සීමාවට ළඟා වූ බැවින් කෙටි කර ඇත. නිල හදිසි උපදෙස් සඳහා DMC 117 අමතන්න.]",
            "ta": "\n\n[குறிப்பு: பதில் நீள வரம்பை எட்டியதால் சுருக்கப்பட்டது. உத்தியோகபூர்வ அவசர உதவிக்கு DMC 117 ஐ அழைக்கவும்.]",
        }.get(
            lang,
            "\n\n[Note: Response reached the token limit and was trimmed to the last complete sentence. For official emergency directives, call DMC 117.]",
        )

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
            "si": "Respond in natural, accurate Sinhala (සිංහල) without mixing Latin characters into Sinhala words.",
            "ta": "Respond in natural, accurate Tamil (தமிழ்) without mixing scripts unnecessarily.",
        }[lang]

        compact_context = {
            "study_area": context["study_area"],
            "official_warnings": {
                "summary": context["official_warnings"]["summary"],
                "records": context["official_warnings"]["records"],
            },
            "data_availability": context["data_availability"],
            "nbro_reference_criteria": context["nbro_reference_criteria"],
        }

        safety_topic = classify_safety_topic(message)
        reviewed_guidance = get_reviewed_safety_guidance(safety_topic, lang) if safety_topic else None
        glossary_lines = "\n".join(
            f"- {k}: {v.get(lang, v['en'])}" for k, v in TERMINOLOGY_GLOSSARY.items()
        )
        if reviewed_guidance:
            safety_block = (
                "\n\nSafety-Critical Mode:\n"
                "The authoritative safety guidance below is ALREADY shown to the user by the system. "
                "Provide ONLY a brief 1-2 sentence supporting context note (e.g., current stored warning count or missing local data). "
                "Do NOT rewrite, contradict, or repeat the safety steps, and do NOT invent evacuation routes, contacts, or warnings.\n"
                f"Authoritative Guidance Reference:\n{reviewed_guidance}"
            )
        else:
            safety_block = ""

        system_prompt = (
            f"{SYSTEM_SAFETY_PROMPT}\n\n"
            f"{CONCISE_STYLE_PROMPT}\n\n"
            f"Protected Terminology ({lang}):\n{glossary_lines}\n\n"
            f"Language Requirement: {lang_instruction}{safety_block}\n\n"
            f"Verified Platform Context (JSON):\n{json.dumps(compact_context, ensure_ascii=False)}"
        )

        history_window = conv["messages"][-6:] + [{"role": "user", "content": message}]
        supporting_label = {
            "si": "අමතර පද්ධති සටහන (AI)",
            "ta": "கூடுதல் முறைமைக் குறிப்பு (AI)",
        }.get(lang, "Supporting Context Note (AI)")
        unavailable_note_label = {
            "si": "[සටහන: අමතර AI පැහැදිලි කිරීම ලබා ගත නොහැකි වූ බැවින් සමාලෝචිත නිල ආරක්ෂිත උපදෙස් පමණක් පෙන්වනු ලැබේ.]",
            "ta": "[குறிப்பு: கூடுதல் AI விளக்கம் கிடைக்காததால் சரிபார்க்கப்பட்ட பாதுகாப்பு வழிகாட்டுதல் மட்டுமே காட்டப்படுகிறது.]",
        }.get(
            lang,
            "[Note: Additional AI explanation was unavailable or unreliable, so only the reviewed safety guidance is shown.]",
        )

        safety_disabled_notice = {
            "si": (
                f"[සටහන: සිංහල ආරක්ෂිත පිළිතුරු සඳහා AI අමතර සටහන් තාවකාලිකව අක්‍රිය කර ඇත; "
                f"දේශීයව ගබඩා කර ඇති සත්‍යාපිත නිල අනතුරු ඇඟවීම්: {context['official_warnings']['summary']['total_records']}.]"
            ),
            "ta": (
                f"[குறிப்பு: தமிழ் பாதுகாப்பு பதில்களுக்கான AI கூடுதல் குறிப்புகள் தற்காலிகமாக நிறுத்தப்பட்டுள்ளன; "
                f"உள்ளூரில் சேமிக்கப்பட்ட உத்தியோகபூர்வ எச்சரிக்கைகள்: {context['official_warnings']['summary']['total_records']}.]"
            ),
        }

        provider_status = "llm_ok"
        if reviewed_guidance and lang in ("si", "ta"):
            # Temporarily disable generated LLM supporting notes for Sinhala & Tamil safety-critical topics
            # to prevent unreviewed claims about official warnings or thresholds.
            provider_status = "safety_template_only"
            reply = f"{reviewed_guidance}\n\n{safety_disabled_notice[lang]}"
        else:
            try:
                llm_res = self.provider.generate_with_meta(system_prompt=system_prompt, messages=history_window)
                is_safe, _ = validate_llm_safety_output(llm_res.content)
                if reviewed_guidance:
                    if llm_res.truncated or not is_safe:
                        provider_status = "safety_template_fallback"
                        reply = f"{reviewed_guidance}\n\n{unavailable_note_label}"
                    else:
                        reply = f"{reviewed_guidance}\n\n{supporting_label}:\n{llm_res.content}"
                else:
                    if not is_safe:
                        provider_status = "fallback_no_llm"
                        reply = self._build_grounded_fallback(message, lang, context, reason_status="safety_validation_fallback")
                    elif llm_res.truncated:
                        provider_status = "llm_truncated_recovered"
                        trimmed = self._trim_truncated_reply(llm_res.content)
                        reply = f"{trimmed}{self._truncation_notice(lang)}"
                    else:
                        reply = llm_res.content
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
