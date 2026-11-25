# ClimateGuard AI — Day 13: Ollama Integration & Multilingual Verification Report

**Date**: 2026-11-25  
**Scope**: Day 13 additional requirements for local Ollama (`qwen3.5:9b`) `.env` verification, `120s` / `300`-token default testing, trilingual flood safety evaluation, memory footprint measurement, and fallback verification.  
**Model Tested**: `qwen3.5:9b` (`6.6 GB` on disk, `9.7B`, `Q4_K_M`, Ollama CLI `0.33.2`)

---

## 1. Local `.env` Configuration Verification

- **Initial Finding**: Prior to this check, only `.env.example`, `frontend/.env.example`, and `frontend/.env.local` existed in the repository; no root `.env` file existed, `.gitignore` did not ignore `.env`, and the FastAPI backend did not automatically load a root `.env` file (`python-dotenv` is not in `backend/requirements.txt`).
- **Fixes Applied**:
  - Added `.env` to [`.gitignore`](file:///d:/ClimateGuard%20AI/.gitignore) so local environment files are never committed.
  - Added `load_local_env()` (using `os.environ.setdefault` so explicit shell environment variables take precedence) to [`load_api_settings()`](file:///d:/ClimateGuard%20AI/backend/src/api/config.py).
  - Created local `d:\ClimateGuard AI\.env` from [`.env.example`](file:///d:/ClimateGuard%20AI/.env.example) with:
    ```env
    OLLAMA_BASE_URL=http://127.0.0.1:11434
    OLLAMA_MODEL=qwen3.5:9b
    OLLAMA_TIMEOUT_SECONDS=120
    OLLAMA_NUM_PREDICT=300
    ```
- **Verified Runtime Values** (loaded cleanly from `.env` with all `OLLAMA_*` shell variables cleared beforehand):
  - `OLLAMA_BASE_URL`: `http://127.0.0.1:11434`
  - `OLLAMA_MODEL`: `qwen3.5:9b`
  - `OLLAMA_TIMEOUT_SECONDS`: `120.0`
  - `OLLAMA_NUM_PREDICT`: `300`
  - `OllamaLLMProvider.check_health()`: `available=True`, `"Ollama running with model 'qwen3.5:9b'."`

---

## 2. Proposed Default Configuration (`120s` Timeout / `300` Tokens) — Flood Safety Tests

All three tests were executed live against `http://127.0.0.1:11434` via `AssistantService.chat(..., preferred_language=...)` using `OLLAMA_TIMEOUT_SECONDS=120` and `OLLAMA_NUM_PREDICT=300` (with `think=False`).

| Language | Prompt Focus | Response Time | Completion Status | Output Length | Observed Truncation / Quality |
| --- | --- | --- | --- | --- | --- |
| **English (`en`)** | Flood safety instructions for Kalu Ganga basin | **108.43s** (includes cold model load) | `llm_ok` | 1145 chars | Included safety notice, DMC hotline `117`, Met Dept & DMC URLs; **truncated mid-word** at 300-token cap (`Ratnapura & Kal`) before completing the safety checklist. |
| **Sinhala (`si`)** | ගංවතුර ආරක්ෂිත උපදෙස් (Kalu Ganga flood safety) | **76.38s** | `llm_ok` | 417 chars | **Truncated mid-sentence** at 300-token cap (`...සෑම විටම`) before listing safety actions; contained **unnatural wording & mixed script** (details below). |
| **Tamil (`ta`)** | வெள்ளப் பாதுகாப்பு வழிமுறைகள் (Kalu Ganga flood safety) | **78.21s** | `llm_ok` | 621 chars | Included research prototype notice and DMC `117` / `+94 112 136 222`; **truncated mid-word** at 300-token cap (`இலங்கை வானில`) before completing the numbered safety steps. |

---

## 3. Sinhala Response Quality & Truncation Assessment

Inspecting the actual Sinhala output produced under `OLLAMA_NUM_PREDICT=300`:

1. **Truncation**: The response stopped mid-sentence after the disclaimer (`...ප්‍රතිපත්ති සඳහා සෑම විටම`) without reaching actionable flood safety steps, because Sinhala Unicode text consumes significantly more subword tokens per sentence than English, exhausting the `300`-token budget on the preamble and disclaimer.
2. **Unnatural Wording & Mixed-Script Artifacts**:
   - Mixed Sinhala/Latin spelling: `කලුතara` instead of `කළුතර` (Kalutara).
   - Awkward/inaccurate agency translation: `නිල විපත ප්‍රතිසංස්කරණ කාර්යාලයක් (DMC)` ("official disaster reconstruction office") instead of `ආපදා කළමනාකරණ මධ්‍යස්ථානය (DMC)`.
   - Unnatural phrasing: `ඔබ සැලකිල්ලට ගත් බවට පෙනෙන තත්ත්වයන්` and `නිල ඇඳුමට යෙදෙන ප්‍රතිපත්ති` (garbled translation of official policies/directives).
3. **Conclusion**: **Multilingual quality is NOT production-ready.** Successful `llm_ok` HTTP completion proves pipeline connectivity only; Sinhala (and token-budgeted Tamil/English) responses require human linguistic review, prompt/system-context trimming, or a stronger multilingual model before any public-facing use.

---

## 4. Memory Consumption & Practical Performance

Measured via `ollama ps` and Windows `Get-Process` immediately after live inference:

- **Model Runtime Footprint (`ollama ps`)**:
  - Model: `qwen3.5:9b`
  - Loaded Memory Size: **6.1 GB**
  - Compute Split: **73% CPU / 27% GPU**
  - Context Window: `4096`
- **Ollama Host Processes (`Get-Process`)**:
  - `ollama`: Working Set `19.2 MB`, Private Memory `99 MB`
  - `ollama app`: Working Set `14.4 MB`, Private Memory `57 MB`
- **Practical Performance Limitations**:
  - Because **73% of the 6.1 GB model runs on CPU**, single-turn latency is **76s–108s** under `120s` / `300` tokens.
  - English (`108.43s`) came within **11.6s** of the `120s` timeout during cold load.
  - Because `SYSTEM_SAFETY_PROMPT` + serialized JSON context consumes prompt tokens and `OLLAMA_NUM_PREDICT=300` is small for Sinhala/Tamil subword tokenization, replies frequently truncate before finishing actionable safety checklists.

---

## 5. Fallback & Automated Test Verification

- **Timeout Fallback** (`default_timeout_seconds=0.05` against live Ollama):
  - Elapsed: `0.08s`
  - Status: `timeout_fallback` (returned grounded fallback without fabricating AI output).
- **Unavailable-Provider Fallback** (`base_url="http://127.0.0.1:11439"`):
  - Elapsed: `2.03s`
  - Status: `fallback_no_llm` (returned grounded rainfall safety guidance with DMC `117`).
- **Backend Automated Suite** (`python -m pytest backend/tests`):
  - **91 passed** (see test run output after `.env` loader changes).
