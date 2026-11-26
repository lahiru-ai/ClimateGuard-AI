# ClimateGuard AI — Day 14 Final Deployment & Project Completion Report

**Date**: 2026-11-26  
**Base Commit**: `8075fa6`  
**Status**: Day 14 of 14 Complete (**98/98** backend tests, `tsc --noEmit`, `next lint`, `next build` passed)

---

## 1. Zero-Cost Deployment Architecture

- **Frontend (Vercel Hobby Free)**:
  - Root directory: `frontend`, security headers configured in [`frontend/vercel.json`](file:///d:/ClimateGuard%20AI/frontend/vercel.json) (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`).
  - Public backend URL configured via `NEXT_PUBLIC_API_BASE_URL`.
- **Backend (Render Free Docker Web Service / Container)**:
  - Containerized in [`backend/Dockerfile`](file:///d:/ClimateGuard%20AI/backend/Dockerfile) (`python:3.12-slim`, `CG_ENV=production`, `uvicorn backend.src.api.main:app --host 0.0.0.0 --port ${PORT:-8000}`).
  - Blueprint in [`render.yaml`](file:///d:/ClimateGuard%20AI/render.yaml) with `healthCheckPath: /api/v1/health` and explicit `CG_CORS_ORIGINS`.
  - Operational guide in [`docs/DEPLOYMENT.md`](file:///d:/ClimateGuard%20AI/docs/DEPLOYMENT.md).
- **Local AI (Ollama `qwen3.5:9b`)**:
  - Remains configurable via `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `OLLAMA_TIMEOUT_SECONDS`, `OLLAMA_NUM_PREDICT`.
  - **Not** exposed publicly; local Windows hardware is not treated as a permanent cloud server. When unreachable in cloud deployments, the assistant uses verified trilingual fallbacks (`fallback_no_llm` / `safety_template_only`).

---

## 2. Production Security Hardening

- **Swagger/OpenAPI disabled in production**: [`create_app()`](file:///d:/ClimateGuard%20AI/backend/src/api/main.py) sets `docs_url=None`, `redoc_url=None`, and `openapi_url=None` when `CG_ENV=production`.
- **Notification `X-User-Id` restricted in production**: [`get_authenticated_user()`](file:///d:/ClimateGuard%20AI/backend/src/api/v1/notifications_routes.py) rejects `X-User-Id` with `403 Forbidden` when `CG_ENV=production` until real JWT/Supabase authentication is integrated, and `X-User-Id` is omitted from production `allow_headers`.
- **CORS & Secrets**: `CG_ENV=production` keeps `cors_allowed_origins=[]` unless `CG_CORS_ORIGINS` is explicitly configured; `.env` and `frontend/.env.local` are Git-ignored (`git check-ignore -v`); external email/push/WhatsApp delivery remains disabled; `METEO_WAS_API_KEY` remains backend-only.

---

## 3. Disaster-Information Governance

ClimateGuard AI remains strictly a **research and demonstration prototype**:
- Prototype risk categories (`Low`, `Moderate`, `High`, `Very High`, `Insufficient Data`) are never presented as official warnings (`is_official_warning=False`).
- Uncalibrated scores are never presented as calibrated probabilities.
- `data/geo/kalu_ganga_basin.geojson` remains explicitly flagged as an unverified schematic AOI (`is_verified_watershed=False`), and reference points are not real monitoring stations.
- Missing local datasets (Copernicus DEM GLO-30, CHIRPS/IMERG/ERA5, local disaster records) remain explicitly disclosed as unavailable.
- Official warning views preserve issuing authority, source links, and validity metadata, directing emergencies to Sri Lanka's DMC (`117`), NBRO, Department of Meteorology, and Department of Irrigation.
- Sinhala and Tamil safety-critical assistant topics use reviewed templates only (`safety_template_only`) with LLM supporting notes disabled pending human review.

---

## 4. Final Verification Results

- `python -m pytest backend/tests`: **98 passed in 1.28s** (includes new `test_production_hardening_disables_docs_and_blocks_x_user_id` verifying `CG_ENV=production` disables `/docs`/`/redoc`/`/openapi.json` and returns `403` for `X-User-Id`).
- `npm --prefix frontend run typecheck`: `tsc --noEmit` — **exit code 0**
- `npm --prefix frontend run lint`: **No ESLint warnings or errors**
- `npm --prefix frontend run build`: **Compiled in 2.4s**, **13/13 static pages**
- `git check-ignore -v .env frontend/.env.local`: Both ignored via `.gitignore`.
