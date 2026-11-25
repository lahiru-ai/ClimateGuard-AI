# ClimateGuard AI — Day 12 Multilingual AI Assistant Report

**Date**: 2026-11-25  
**Base Commit**: `8f99c11`  
**Status**: Complete (90/90 backend tests + `tsc` + `eslint` + `next build` passed; awaiting approval for Day 13)  

---

## 1. Architecture & Local LLM Choice

- **Local LLM Provider**: Zero-cost **Ollama** (`OLLAMA_BASE_URL=http://127.0.0.1:11434`, `OLLAMA_MODEL=qwen3.5:9b`, `OLLAMA_TIMEOUT_SECONDS=120`, `OLLAMA_NUM_PREDICT=300`) via modular `LLMProvider` ABC ([llm_provider.py](file:///d:/ClimateGuard%20AI/backend/src/assistant/llm_provider.py)). All provider settings remain configurable via environment variables.
- **Environment Check & Live Verification**: `ollama` CLI (`0.33.2`) with `qwen3.5:9b` (6.6 GB, `Q4_K_M`, `thinking` capability; invoked with `think: false` for lower latency) was verified live against `http://127.0.0.1:11434`. When Ollama is offline or times out, `AssistantService` returns an honest trilingual grounded fallback (`fallback_no_llm` / `timeout_fallback`) without pretending an AI completion was generated.
- **Startup Commands**:
  ```bash
  ollama serve
  ollama pull qwen3.5:9b
  python -m uvicorn backend.src.api.main:app --host 127.0.0.1 --port 8000 --reload
  ```

---

## 2. Language Support, Context Retrieval & Safety Controls

- **Multilingual Detection ([language.py](file:///d:/ClimateGuard%20AI/backend/src/assistant/language.py))**: Supports English (`en`), Sinhala (`si`, `U+0D80–U+0DFF`), and Tamil (`ta`, `U+0B80–U+0BFF`) via manual selection, explicit language phrases, Unicode script detection, and conversation consistency. Prompts for clarification when script is uncertain.
- **Context Retrieval ([context_retriever.py](file:///d:/ClimateGuard%20AI/backend/src/assistant/context_retriever.py))**: Grounds responses in `WarningService`, `AssessmentService.get_data_availability()`, `HistoricalBaselinePipeline`, and `NBRO_THRESHOLDS`, attaching structured `sources_used` and missing-dataset notices. Does not expose private per-user notification data.
- **Safety Controls ([safety.py](file:///d:/ClimateGuard%20AI/backend/src/assistant/safety.py))**: Enforces all 10 mandatory safety rules in `SYSTEM_SAFETY_PROMPT`, blocks prompt-injection attempts (`detect_prompt_injection` $\rightarrow$ `safety_guard_triggered`), includes DMC Emergency Hotline `117`, and attaches trilingual prototype disclaimers.

---

## 3. API Endpoints & Frontend UI

- **Backend ([assistant_routes.py](file:///d:/ClimateGuard%20AI/backend/src/api/v1/assistant_routes.py))**:
  - `POST /api/v1/assistant/chat` (1–1500 char validation, `preferred_language`, `conversation_id`)
  - `GET /api/v1/assistant/health`
  - `GET /api/v1/assistant/suggestions`
- **Frontend ([assistant/page.tsx](file:///d:/ClimateGuard%20AI/frontend/src/app/assistant/page.tsx), [AppShell.tsx](file:///d:/ClimateGuard%20AI/frontend/src/components/AppShell.tsx))**:
  - Enabled `/assistant` in sidebar navigation with conversational bubbles, language selector (`Auto` / `English` / `සිංහල` / `தமிழ்`), New Chat & Clear buttons, 6 suggested questions, source references, and provider-status badge.

---

## 4. Verification Results

- **Backend (`python -m pytest backend/tests`)**: **90 passed in 1.04s** (includes 5 new Day 12 tests in [test_assistant.py](file:///d:/ClimateGuard%20AI/backend/tests/test_assistant.py) with mocked `LLMProvider` implementations).
- **TypeScript (`npm --prefix frontend run typecheck`)**: `tsc --noEmit` exited `0`.
- **ESLint (`npm --prefix frontend run lint`)**: `✔ No ESLint warnings or errors`.
- **Production Build (`npm --prefix frontend run build`)**:
  ```text
  ✓ Compiled successfully in 4.4s
  ✓ Generating static pages (13/13)
  ```
  `/assistant` built at `5.66 kB` (`109 kB` First Load JS).

- **Live Ollama `qwen3.5:9b` Verification**:
  - Connectivity & availability (`/api/tags`): `available=True` for `qwen3.5:9b` (6.6 GB).
  - Live inference (`OLLAMA_NUM_PREDICT=220`, `think=False`): English `18.67s` (`llm_ok`), Sinhala `55.63s` (`llm_ok`), Tamil `23.81s` (`llm_ok`).
  - Fallback checks: `0.05s` timeout triggered `timeout_fallback`; unreachable port (`127.0.0.1:11439`) triggered `fallback_no_llm`.

---

## 5. Known Limitations & Future Improvements
1. Conversations are stored in-memory in `AssistantService` (no sensitive personal data stored) and reset on backend restart.
2. **Local LLM latency & Sinhala generation**: `qwen3.5:9b` (6.6 GB) takes ~19–24s for English/Tamil and ~56s+ for Sinhala on this host (and timed out at 120s when `num_predict` was unbounded). Sinhala output can also truncate at low `OLLAMA_NUM_PREDICT` limits and occasionally exhibits minor phrasing artifacts.
3. Future improvement: persist conversation turns in Supabase PostgreSQL with user-scoped RLS and add streaming responses.
