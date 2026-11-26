# ClimateGuard AI — Zero-Cost Deployment & Operations Guide

> **Mandatory Governance Notice:** ClimateGuard AI is a **research and demonstration prototype** for selected areas of the Kalu Ganga basin, Sri Lanka. It is **not** an official public warning service and must **never** be presented as replacing the Disaster Management Centre (DMC, Hotline: `117`), National Building Research Organisation (NBRO), Department of Meteorology, or Department of Irrigation.

---

## 1. Zero-Cost Deployment Architecture

| Tier | Recommended Free Host | Configuration | Notes & Limitations |
| --- | --- | --- | --- |
| **Frontend** | **Vercel** (Hobby Free) | Root directory: `frontend`, [`frontend/vercel.json`](file:///d:/ClimateGuard%20AI/frontend/vercel.json), `NEXT_PUBLIC_API_BASE_URL=https://<your-backend-host>` | Static/SSR Next.js 15 build; security headers configured. |
| **Backend** | **Render** (Free Docker Web Service) or Docker host | [`backend/Dockerfile`](file:///d:/ClimateGuard%20AI/backend/Dockerfile), [`render.yaml`](file:///d:/ClimateGuard%20AI/render.yaml), `healthCheckPath: /api/v1/health` | Free-tier instances sleep after inactivity (~30–60s cold start). In-memory assistant/notification stores reset on restart. |
| **Local AI (Optional)** | **Local Windows 11 / Ollama** (`qwen3.5:9b`) | `OLLAMA_BASE_URL=http://127.0.0.1:11434` (local dev only) | **Never** expose port `11434` publicly or treat a laptop as a cloud server. Without Ollama, the backend automatically uses verified trilingual fallbacks (`fallback_no_llm` / `safety_template_only`). |

---

## 2. Production Security Checklist

When deploying with `CG_ENV=production`:
1. **Swagger/OpenAPI disabled**: `/docs`, `/redoc`, and `/openapi.json` are disabled automatically in [`main.py`](file:///d:/ClimateGuard%20AI/backend/src/api/main.py).
2. **Restrictive CORS**: `CG_CORS_ORIGINS` must list your exact frontend origin(s) (empty by default in production).
3. **`X-User-Id` demo auth blocked**: [`notifications_routes.py`](file:///d:/ClimateGuard%20AI/backend/src/api/v1/notifications_routes.py) returns `403 Forbidden` for `/api/v1/notifications*` when `CG_ENV=production` until proper JWT/Supabase Auth is integrated.
4. **External delivery disabled**: Email, Web Push, and WhatsApp dispatch remain disabled unless explicitly configured and opted-in.
5. **Secrets & `.env`**: `.env` and `.env*.local` are Git-ignored ([`.gitignore`](file:///d:/ClimateGuard%20AI/.gitignore)). `METEO_WAS_API_KEY` remains backend-only.

---

## 3. Data Provenance & Known Limitations

- **Unverified AOI & Reference Points**: `data/geo/kalu_ganga_basin.geojson` is a schematic AOI (`is_verified_watershed=False`), and reference points are not verified gauge stations.
- **Missing Local Archives**: Copernicus DEM GLO-30 (`N06E079`, `N06E080`), CHIRPS/IMERG/ERA5 historical rainfall archives, and verified local disaster records are not yet downloaded locally (`data/availability` reports them honestly as unavailable).
- **Multilingual AI Guardrail**: Sinhala and Tamil safety-critical topics (`heavy_rainfall`, `flood_evacuation`, `landslide_warning`, `official_warning_interpretation`, `emergency_contacts`) use reviewed predefined templates (`safety_template_only`) with LLM supporting notes disabled pending human linguistic review.
