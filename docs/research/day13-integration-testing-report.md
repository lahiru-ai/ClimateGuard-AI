# ClimateGuard AI — Day 13: Ollama Integration & Multilingual Verification Report

**Date**: 2026-11-25  
**Scope**: Day 13 Ollama (`qwen3.5:9b`) `.env` verification, `180s` / `480`-token optimisation, cold-start vs. warm-request benchmarking across 4 safety/information scenarios (EN, SI, TA), linguistic safety audit, 5-mode fallback verification, and security/automated test checks.  
**Model Tested**: `qwen3.5:9b` (`6.6 GB` on disk, `9.7B`, `Q4_K_M`, Ollama CLI `0.33.2`)

---

## 1. Local `.env`, Security & Configuration Verification

- **`.gitignore` & Credentials**: `.env` is explicitly ignored in [`.gitignore`](file:///d:/ClimateGuard%20AI/.gitignore) (verified via `git check-ignore -v .env` $\rightarrow$ `.gitignore:35:.env`), and no credentials appear in commits.
- **Environment-Driven Loading & Precedence**: [`load_local_env()`](file:///d:/ClimateGuard%20AI/backend/src/api/config.py) loads root `.env` using `os.environ.setdefault`, ensuring explicit shell environment variables override `.env` (verified by unit test `test_shell_env_overrides_local_dotenv`).
- **Updated Local `.env` / `.env.example` Defaults**:
  - `OLLAMA_BASE_URL=http://127.0.0.1:11434`
  - `OLLAMA_MODEL=qwen3.5:9b`
  - `OLLAMA_TIMEOUT_SECONDS=180` (increased from `120` after observing `108.4s–122.3s` latency)
  - `OLLAMA_NUM_PREDICT=480` (increased from `300` to reduce mid-word truncation)

---

## 2. Optimisations Applied (Without Rebuilding or Replacing `qwen3.5:9b`)

1. **Concise Style & Context Trimming** ([`safety.py`](file:///d:/ClimateGuard%20AI/backend/src/assistant/safety.py), [`service.py`](file:///d:/ClimateGuard%20AI/backend/src/assistant/service.py)): Added `CONCISE_STYLE_PROMPT` (short paragraphs, max 3–5 practical steps, no raw URLs unless asked) and removed verbose `sources_used` / `authorities` URL arrays from the LLM system JSON.
2. **Reviewed Predefined Safety Guidance** ([`safety.py`](file:///d:/ClimateGuard%20AI/backend/src/assistant/safety.py)): Added reviewed EN/SI/TA general preparedness templates for `heavy_rainfall`, `flood_evacuation`, and `landslide_warning` (explicitly separated from location-specific official orders, citing DMC `117` and NBRO criteria) used both to ground the LLM and in fallbacks.
3. **Truncation, Empty & Invalid Response Handling** ([`llm_provider.py`](file:///d:/ClimateGuard%20AI/backend/src/assistant/llm_provider.py), [`service.py`](file:///d:/ClimateGuard%20AI/backend/src/assistant/service.py)):
   - Validates JSON structure (`dict`, `message.content` string, non-empty); empty or malformed responses raise `LLMProviderUnavailableError` $\rightarrow$ `fallback_no_llm`.
   - Detects `done_reason == "length"` (`truncated=True`), trims back to the last complete sentence/line, appends reviewed safety guidance (if applicable) and a localized truncation notice, and returns `provider_status="llm_truncated_recovered"`.

---

## 3. Configuration Comparison (`120s / 300 tokens` vs. `180s / 480 tokens`)

- **Before (`120s` / `300` tokens)**: All 3 flood-safety turns (EN `108.43s`, SI `76.38s`, TA `78.21s`) truncated mid-word or mid-sentence before completing safety steps.
- **After (`180s` / `480` tokens + concise prompt + reviewed guidance)**:
  - **9 of 12** turns completed cleanly (`llm_ok`, 0 timeouts).
  - **3 of 12** turns (`SI landslide_warning`, `SI official_vs_prototype`, `TA landslide_warning`) hit the `480`-token cap and recovered cleanly via `llm_truncated_recovered` without mid-word cut-offs.
  - Note that `SI landslide_warning` (`122.29s`) and `TA landslide_warning` (`120.10s`) exceeded `120s` and would have timed out without the `180s` timeout budget.

---

## 4. Cold-Start vs. Warm-Request Performance Benchmark (`180s` / `480` tokens)

*Note: Cold-start and warm-request latencies are not equivalent; the first request includes loading the 6.1 GB model into CPU/GPU memory.*

| Phase | Lang | Scenario | Latency | Status | Length | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| **Cold** | `en` | `heavy_rainfall` | **96.48s** | `llm_ok` | 960 chars | Complete 4 steps; includes cold model load (`ollama ps` empty beforehand). |
| **Warm** | `en` | `flood_evacuation` | **53.54s** | `llm_ok` | 792 chars | Complete 3 steps; ~44% faster than cold start. |
| **Warm** | `en` | `landslide_warning` | **64.82s** | `llm_ok` | 1098 chars | Complete NBRO Levels 1–3 + safety steps. |
| **Warm** | `en` | `official_vs_prototype` | **60.82s** | `llm_ok` | 1174 chars | Complete structured comparison. |
| **Warm** | `si` | `heavy_rainfall` | **107.26s** | `llm_ok` | 567 chars | Complete 4 steps; minor spelling quirk (`අධ්‍යයණමය`). |
| **Warm** | `si` | `flood_evacuation` | **118.23s** | `llm_ok` | 654 chars | **Critical disclaimer inversion** + mixed script (see §5). |
| **Warm** | `si` | `landslide_warning` | **122.29s** | `llm_truncated_recovered` | 1276 chars | LLM part mistranslated `mm/24h` as `mm/sec`; recovered with reviewed NBRO guidance. |
| **Warm** | `si` | `official_vs_prototype` | **120.43s** | `llm_truncated_recovered` | 733 chars | Trimmed cleanly; mistranslated DMC name (see §5). |
| **Warm** | `ta` | `heavy_rainfall` | **108.71s** | `llm_ok` | 901 chars | Complete 4 steps; mixed `(Ratnapura & Kalutara)`. |
| **Warm** | `ta` | `flood_evacuation` | **88.21s** | `llm_ok` | 729 chars | Complete 3 steps; mistranslated app name (`காலிமீன் காப்பாளர் AI`). |
| **Warm** | `ta` | `landslide_warning` | **120.10s** | `llm_truncated_recovered` | 1749 chars | Recovered cleanly with reviewed NBRO Tamil guidance. |
| **Warm** | `ta` | `official_vs_prototype` | **117.72s** | `llm_ok` | 1075 chars | Complete; inaccurate phrasing (`சிங்கள அரசின்...` instead of Sri Lankan government). |

**Memory Footprint (`ollama ps` post-run)**:
- `qwen3.5:9b`: **6.1 GB** loaded across **73% CPU / 27% GPU** (`CONTEXT 4096`).

---

## 5. Multilingual Safety & Linguistic Audit (Sinhala & Tamil)

**Multilingual LLM output quality is NOT production-ready without human review.** Even when `llm_ok` is returned:

- **Sinhala (`si`) Issues Observed**:
  1. **Meaning inversion in disclaimer** (`flood_evacuation`): Wrote *"ClimateGuard AI පර්යේෂණාත්මක මාදිලිය බැවින්, එය නිල ආපදා අවවාද වෙනුවට සැලකිය යුතුය"* ("...should be considered *instead of* official disaster warnings" — omitted `නොවේ`), reversing the intended safety rule. (Note: the separate API `disclaimer` field from `DISCLAIMERS_BY_LANG["si"]` remains accurate.)
  2. **Unit/agency mistranslations**: `24 පැයකට තත්පර 75 මි.මීටර්` ("75 mm per second for 24 hours") in `landslide_warning`; `ශ්‍රී ලංකා ඩිස්ට්‍රික් මැනේජ්මන්ට් කොමිෂන් සභාව (DMC)` in `official_vs_prototype`.
  3. **Mixed-script & unnatural phrasing**: `(High Ground)`, `(Official Disaster Warnings)`, `තීව්‍රව වළකින්න`, `අධ්‍යයණමය`.
- **Tamil (`ta`) Issues Observed**:
  1. **Mistranslations**: `காலிமீன் காப்பாளர் AI` for ClimateGuard AI; `சிங்கள அரசின் பேரழிவு மேலாண்மை கழகம்` ("Sinhala government's disaster management board" instead of Sri Lankan DMC); inaccurate expansion of NBRO.
  2. **Mixed-script**: `(Ratnapura & Kalutara)`, `(Research Prototype)`, `(Official Warning)`.

Because of these model-level translation errors, **reviewed predefined EN/SI/TA safety guidance** and hardcoded `DISCLAIMERS_BY_LANG` are mandatory safety guardrails.

---

## 6. Fallback & Automated Verification Results

- **5 Fallback Modes Verified**:
  1. Ollama unavailable (`127.0.0.1:11439`) $\rightarrow$ `fallback_no_llm` (live tested: `2.03s`).
  2. Request timeout (`0.05s`) $\rightarrow$ `timeout_fallback` (live tested: `0.08s`).
  3. Output truncation (`done_reason="length"`) $\rightarrow$ `llm_truncated_recovered` (live tested 3x + unit tested).
  4. Empty model response (`"   "`) $\rightarrow$ `fallback_no_llm` (unit tested via mocked `urlopen`).
  5. Invalid JSON / missing `message.content` $\rightarrow$ `fallback_no_llm` (unit tested via mocked `urlopen`).
- **Backend Automated Suite** (`python -m pytest backend/tests`): **96 passed in 1.19s** (includes 12+ assistant safety, disclaimer, protected-term, unit, truncation, fallback, and prompt-injection tests in [`test_assistant.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_assistant.py), plus GIS/point-in-polygon, flood/landslide API, warning lifecycle, notification dedup/read-unread/user-isolation, and `.env` precedence tests).
- **Frontend Checks** (`npm --prefix frontend run typecheck`, `lint`, `build`):
  - `tsc --noEmit`: **exit code 0**
  - `next lint`: **No ESLint warnings or errors**
  - `next build`: **Compiled in 2.4s**, **13/13 static pages** (`/assistant` `5.66 kB`, `109 kB` First Load JS).

---

## 7. Day 13 Final Safety Remediation & Full Integration Summary

### Safety Remediation Implemented
- **Safety-Critical Template Separation** ([`safety.py`](file:///d:/ClimateGuard%20AI/backend/src/assistant/safety.py), [`service.py`](file:///d:/ClimateGuard%20AI/backend/src/assistant/service.py)): Covered all 5 safety-critical categories (`heavy_rainfall`, `flood_evacuation`, `landslide_warning`, `official_warning_interpretation`, `emergency_contacts`) with reviewed EN/SI/TA `REVIEWED_SAFETY_GUIDANCE` as the authoritative primary content; the LLM provides only an optional 1–2 sentence supporting context note.
- **Protected Information & Disclaimer Handling**: Added `TERMINOLOGY_GLOSSARY` and `validate_llm_safety_output()` to protect `ClimateGuard AI`, `DMC`, `NBRO`, `117`, `mm/24h`, and `mm/1h`, and to block disclaimer inversions or mistranslations. `DISCLAIMERS_BY_LANG` is attached directly by `AssistantService` (the LLM is instructed not to generate disclaimers).
- **Safety-Critical Truncation Recovery**: When a safety-critical LLM note is truncated (`done_reason="length"`) or fails `validate_llm_safety_output()`, it is discarded rather than appended, returning the complete reviewed template with a localized disclosure (`provider_status="safety_template_fallback"`).

### Post-Remediation Live Ollama Verification (`qwen3.5:9b`, `180s` / `480` tokens)
- **Sinhala `flood_evacuation`**: `165.57s`, `llm_ok` (1037 chars) — authoritative reviewed Sinhala steps displayed first (`DMC`, `117` preserved), no disclaimer inversion, `DISCLAIMERS_BY_LANG["si"]` intact.
- **Tamil `landslide_warning`**: `120.92s`, `llm_ok` (1546 chars) — authoritative reviewed Tamil steps displayed first (`mm/24h`, `mm/1h`, `NBRO`, `DMC`, `117` preserved), `DISCLAIMERS_BY_LANG["ta"]` intact. *Remaining limitation*: the Tamil AI supporting note conflated NBRO reference criteria with official NBRO warnings (*"NBRO வெளியிடும் மண்சரிவு எச்சரிக்கைகள் உத்தியோகபூர்வ எச்சரிக்கை அல்ல"*), confirming human linguistic review remains mandatory and automated tests do not prove production-ready translation quality.

### Browser Smoke Test (`http://localhost:3000`) & Remaining Limitations
- **Routes Checked**: `/`, `/flood-assessment`, `/landslide-assessment`, `/risk-map`, `/warning-centre`, `/notifications`, `/assistant`, `/data-sources`, `/about`.
- **Observed Results**: All 9 routes returned HTTP 200 SSR HTML with expected headings, forms, language selector (`Auto-detect`, `English`, `සිංහල`, `தமிழ்`), 6 suggested prompts, and prototype notices (after an initial HTTP 500 on `/` caused by a pre-existing `next dev` server on `:3000` sharing `.next/` with `npm run build`). Because that pre-existing `:3000` process held stale asset hashes, `/_next/static/css/app/layout.css` and `main-app.js` returned 404 during the smoke test (leaving pages unstyled/unhydrated and API polling stuck on `"Checking API..."`); a pre-existing backend process on `:8000` also lacked the Day 12+ `/api/v1/assistant/health` route. Restarting both servers cleanly from the current commit resolves this.
- **Known Security Limitations**: Notification user isolation currently uses the temporary development-only `X-User-Id` header (must not be exposed as production authentication). No credentials or `.env` files are committed.

---

## 8. Final Day 13 Verification (Post-`7b62723`)

### Task 1: Sinhala & Tamil Safety-Critical Restriction
- **Change**: In [`service.py`](file:///d:/ClimateGuard%20AI/backend/src/assistant/service.py), generated LLM supporting notes are now **temporarily disabled** for Sinhala (`si`) and Tamil (`ta`) across all five safety-critical topics (`heavy_rainfall`, `flood_evacuation`, `landslide_warning`, `official_warning_interpretation`, `emergency_contacts`).
- **Behaviour**: Requests in `si`/`ta` on those topics return `provider_status="safety_template_only"` directly from `REVIEWED_SAFETY_GUIDANCE` + `DISCLAIMERS_BY_LANG` + verified local warning count, without calling the LLM (`0` LLM calls verified via `_SpyProvider`). English safety-critical topics continue using the reviewed template + validated supporting note (`llm_ok` or `safety_template_fallback`).
- **Tests**: Added `test_all_five_safety_topics_en_si_ta_and_si_ta_llm_disabled` in [`test_assistant.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_assistant.py) covering all 5 topics across EN, SI, and TA.

### Task 2: Clean Server Startup & Port Investigation
- **Port Investigation**: `3000` was occupied by an unrelated Portfolio Next.js process (`PID 26284`, `C:\Users\lahir\OneDrive\Desktop\Portfolio\...`) and left untouched; ports `8000` and `3001` were free.
- **Clean Startup**: Built `frontend/.next` cleanly (`npm --prefix frontend run build`) prior to starting `uvicorn backend.src.api.main:app --host 127.0.0.1 --port 8000` and `next start "d:\ClimateGuard AI\frontend" -p 3001` (with `http://localhost:3001` added to `CG_CORS_ORIGINS` in `.env` / `.env.example`).

### Task 3: Real Browser Verification (`http://localhost:3001` $\leftrightarrow$ `http://127.0.0.1:8000`)
- **Asset & Console Health**: **0** browser console/runtime errors and **0** HTTP 404/error responses across HTML, CSS (`_next/static/css/271203ac77da650b.css`), JS chunks, and backend API calls across all 9 routes (`/`, `/flood-assessment`, `/landslide-assessment`, `/risk-map`, `/warning-centre`, `/notifications`, `/assistant`, `/data-sources`, `/about`).
- **API Connectivity**: Status indicator transitioned cleanly from `Checking API...` to **`API Connected`** and **`API v0.7.0-prototype`**.
- **Interactive Flows Verified**:
  - `/flood-assessment` & `/landslide-assessment`: Forms rendered and submitted real API assessments (`Insufficient Data` on empty rainfall; `High` risk, `0.929` uncalibrated index on manual `35/75/160/250` mm input).
  - `/risk-map`: Leaflet container, study-area polygon, layer toggles, and point card (`2745.38 km²`) rendered (OSM basemap tiles rendered grey in the headless browser).
  - `/warning-centre` & `/notifications`: Empty states (`0` bulletins, `0` notifications) and notification preferences UI rendered cleanly.
  - `/assistant`: Language selector, 6 suggested prompts, and provider badge rendered; submitting `"ගංවතුර ඉවත්වීමේ උපදෙස් මොනවාද?"` via `Enter` rendered the reviewed 4-step Sinhala safety template (`safety_template_only`, `lang=si`, DMC `117`, and Sinhala disclaimer).
- **Responsive Layout**: Verified desktop (`1280x800`) and mobile (`390x844`) with working mobile navigation drawer (`Primary Navigation`) and no visual breakage (`375.2px` content width on 8 routes; `390.4px` subpixel width on `/about`).
- **Browser-Observed Minor Issues**: Automated DOM clicks on `"Load Synthetic Test Fixture"` (`/flood-assessment`, `/landslide-assessment`) and `"Send"` (`/assistant`) did not trigger submission in the automated browser session (whereas `Enter` on `/assistant` and `"Run Prototype Assessment"` submitted cleanly).

### Task 4: Final Integration & Security Checks
- `python -m pytest backend/tests`: **97 passed in 1.86s**
- `npm --prefix frontend run typecheck`: `tsc --noEmit` — **exit code 0**
- `npm --prefix frontend run lint`: **No ESLint warnings or errors**
- `npm --prefix frontend run build`: **Compiled in 2.6s**, **13/13 static pages**
- `.env` remains Git-ignored (`git check-ignore -v .env` $\rightarrow$ `.gitignore:35:.env`), with no secrets committed.
