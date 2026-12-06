# ClimateGuard AI: Deployment Optimization and Docker Readiness Audit

**Project Root:** `D:\ClimateGuard AI`  
**Audit Date:** 2026-11-29  
**Scope:** Docker build optimization, dataset storage architecture, production configuration, and deployment verification plan. No application code, datasets, or database contents were modified.

---

## 1. Current Architecture

ClimateGuard AI is split into a Next.js frontend (targeted for Vercel) and a FastAPI backend (targeted for Render Docker Free tier):

- **Frontend (`frontend/`):** Next.js (`^15.1.6`), React 19, Tailwind CSS, Leaflet. Configured via `frontend/next.config.ts` (`reactStrictMode: true`) and `NEXT_PUBLIC_API_BASE_URL` in `frontend/src/lib/api-client.ts`.
- **Backend (`backend/`):** Python 3.12 (`python:3.12-slim` in `backend/Dockerfile`), FastAPI, Uvicorn (`uvicorn backend.src.api.main:app --host 0.0.0.0 --port ${PORT:-8000}`), exposing 35 operations under `/api/v1/*`.
- **Deployment Descriptors:**
  - `backend/Dockerfile` (18 lines): copies `backend/requirements.txt`, `backend/`, and `data/`.
  - `render.yaml` (20 lines): `plan: free`, `runtime: docker`, `healthCheckPath: /api/v1/health`.
  - No `.dockerignore` file exists anywhere in the repository.

---

## 2. Confirmed Problems

1. **Docker Build Bloat (`backend/Dockerfile` line 14 + missing `.dockerignore`):**
   - `COPY data ./data` copies **1,393.40 MB** of raw archives, shapefiles, GeoTIFFs, NetCDFs, and research artifacts into the runtime container.
   - Because no `.dockerignore` exists, `backend/tests/`, `backend/scripts/`, `__pycache__/`, and all unused `data/` subdirectories are sent in the Docker build context.
2. **DEM Cache Invalidation & OOM Risk on Render Free (`backend/src/gis/terrain_service.py` lines 146–151):**
   - `TerrainService.refresh_terrain_cache()` validates `kalu_ganga_terrain_summary.json` using `cache_dem_mtime_ns == dem_stat.st_mtime_ns`.
   - Docker `COPY` resets file modification timestamps (`mtime_ns`), invalidating the precomputed JSON cache and forcing an on-demand `1,980 × 2,880` Priority-Flood + D8 + TWI recomputation in memory—creating a high Out-Of-Memory (OOM) risk on Render Free (512 MB RAM).
3. **Rasterio Omission vs. Catalog Check Mismatch (`backend/requirements.txt`, `terrain_service.py:61`, `data_catalog.py:145`):**
   - `rasterio` is not in `backend/requirements.txt`, so `_HAS_RASTERIO` is `False` in Docker. `TerrainService` skips `.tif` files and reads `kalu_ganga_copernicus_glo30_clipped.asc` (41.03 MB).
   - However, `DataCatalog` (`data_catalog.py:145`) and `AssessmentService` (`assessment_service.py:436`) check `kalu_ganga_copernicus_glo30_clipped.tif` (18.96 MB) to report DEM availability.
4. **Ephemeral Persistence (`data/weather.db`, `notifications/service.py`, `assistant/service.py`):**
   - `render.yaml` (`plan: free`) has no persistent disk or PostgreSQL service. `data/weather.db` (0.41 MB) resets on every redeploy, and `NotificationService` / `AssistantService` store state in Python memory (`dict`).
5. **Production Auth & Config Gaps:**
   - `notifications_routes.py` (`lines 28–35`) blocks `X-User-Id` with HTTP 403 when `CG_ENV=production` (no JWT/Supabase Auth implemented).
   - `render.yaml` omits `CG_ADMIN_API_KEY`, `CG_WEATHER_AUTO_COLLECT_ENABLED`, and `CG_WEATHER_COLLECTION_INTERVAL_MINUTES`.
   - `backend/src/api/main.py` has no structured JSON request logging or rate-limiting middleware.

---

## 3. Dataset Dependency Inventory

Total `data/` size on disk: **1,393.40 MB**.

| Dataset / Directory | Size (MB) | Files | Backend Runtime Status | Loaded When | Action for Docker Image |
|---|---:|---:|---|---|---|
| `data/weather.db` | 0.41 | 1 | **REQUIRED (R/W)** | On-demand (`/weather/*`, `/assessments/*/automatic`, `/data/availability`) | Include seed DB or migrate to PostgreSQL |
| `data/geo/kalu_ganga_basin.geojson` | 0.003 | 1 | **REQUIRED (Read)** | On-demand (`/gis/study-area`, `/data/availability`) | **Include** |
| `data/reference/official_thresholds.json` | 0.004 | 1 | **REQUIRED (Read)** | On-demand (`/data/availability`) | **Include** |
| `data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson` | 0.47 | 1 | **REQUIRED (Read)** | On-demand (`/gis/rivers`, `/assessments/*/automatic`) | **Include** |
| `data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson` | 0.11 | 1 | **REQUIRED (Read)** | On-demand (`/gis/watershed`, `/data/availability`) | **Include** |
| `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc` + `.meta.json` | 41.03 | 2 | **REQUIRED (Read)** | On-demand (`TerrainService` when `rasterio` absent) | **Include** (or mount/object-store) |
| `data/geo/dem/kalu_ganga_terrain_summary.json` | 0.014 | 1 | **REQUIRED (Cache)** | On-demand (`TerrainService`) | **Include** (fix `mtime_ns` check or warm at build) |
| `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.tif` | 18.96 | 1 | **Catalog Check Only** | `DataCatalog` & `AssessmentService` `.exists()` check | Keep if `.exists()` check remains, or update check to `.asc` |
| `data/geo/dem/Copernicus_DSM_COG_10_*.tif` (2 source tiles) | 48.30 | 2 | **UNUSED at runtime** | Never (superseded by clipped mosaic) | **Exclude** |
| `data/raw/administrative_boundaries/` (incl. `geojson_extracted`) | 592.59 | 9 | **UNUSED at runtime** | Research/acquisition scripts only | **Exclude** |
| `data/geo/rivers/raw/` (`HydroRIVERS_v10_as_shp` + zip) | 447.60 | 8 | **UNUSED at runtime** | Acquisition scripts only | **Exclude** |
| `data/geo/watersheds/raw/` (`hybas_as_lev08_v1c` + zip) | 116.67 | 9 | **UNUSED at runtime** | Acquisition scripts only | **Exclude** |
| `data/processed/administrative_boundaries/` | 47.46 | 6 | **UNUSED at runtime** | Research audit scripts only | **Exclude** |
| `data/raw/worldcover_2021/` & `data/processed/worldcover_2021/` | 34.66 | 4 | **UNUSED at runtime** | Not yet wired to API | **Exclude** |
| `data/raw/chirps_v3/` & `data/processed/chirps_v3/` | 27.91 | 84 | **UNUSED at runtime** | `data/historical/` is empty; not wired to API | **Exclude** |
| `data/raw/soilgrids/` & `data/processed/soilgrids/` | 11.34 | 190 | **UNUSED at runtime** | Not yet wired to API | **Exclude** |
| `data/raw/desinventar/` & `data/processed/desinventar/` | 3.86 | 16 | **UNUSED at runtime** | Research audit scripts only | **Exclude** |
| `data/raw/geology/` & `data/processed/geology/` | 1.23 | 4 | **UNUSED at runtime** | Research audit scripts only | **Exclude** |
| `data/raw/official_reference/` | 0.65 | 3 | **UNUSED at runtime** | Research scripts only | **Exclude** |
| `data/manifests/` & `data/manifests/official_reference/` | 0.11 | 13 | **UNUSED at runtime** | Provenance/audit metadata | **Exclude from runtime** (keep in Git) |

**Startup requirement:** None of the datasets are loaded eagerly during FastAPI `create_app()` startup; all are loaded **on demand** by service calls. The backend can start and serve `/api/v1/health`, `/info`, `/assessments/flood`, `/assessments/landslide`, and `/assistant/*` even with zero raw datasets bundled, degrading gracefully to `Insufficient Data` / `UNAVAILABLE` where local archives are absent.

---

## 4. Recommended Docker Changes

1. **Create a root `.dockerignore`:**
   - Exclude `.git/`, `.venv/`, `.venv-gis/`, `frontend/`, `docs/`, `backend/tests/`, `backend/scripts/`, `__pycache__/`, `.pytest_cache/`, `.env`, `*.db-wal`, `*.db-shm`.
   - Exclude all `data/raw/`, `data/processed/`, `data/manifests/`, `data/geo/rivers/raw/`, `data/geo/watersheds/raw/`, and `data/geo/dem/Copernicus_DSM_COG_10_*.tif`.
2. **Switch `backend/Dockerfile` to Selective `COPY`:**
   - Copy `backend/src/` and `backend/config.py` (instead of all `backend/`).
   - Copy only runtime-required `data/` assets:
     - `data/weather.db`
     - `data/geo/kalu_ganga_basin.geojson`
     - `data/reference/official_thresholds.json`
     - `data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson`
     - `data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson`
     - `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc`, `.asc.meta.json`, `kalu_ganga_terrain_summary.json` (and `.tif` if `DataCatalog` still checks `.tif`).
3. **Pin `backend/requirements.txt`:**
   - Lock exact tested versions (e.g., `fastapi==...`, `uvicorn==...`, `pydantic==...`, `numpy==...`) for reproducible builds.

---

## 5. Dataset Storage Architecture

Separate storage into 4 distinct tiers while preserving SHA-256 checksums, manifests (`data/manifests/*.json`), and validation statuses:

| Tier | Contents | Recommended Storage | Provenance & Integrity |
|---|---|---|---|
| **1. Raw Source Archives** | `data/raw/*`, `data/geo/*/raw/*`, unclipped DEM tiles (~1,260 MB) | **Object Storage** (Cloudflare R2 / S3 / GCS) or local research workstation | Immutable; verified via `data/manifests/*` SHA-256 checksums |
| **2. Processed Scientific Datasets** | `data/processed/*` (CHIRPS summaries, SoilGrids, WorldCover, DesInventar, admin boundaries; ~58 MB) | **Object Storage** + selective API sync when endpoints are added | Linked to `dataset-acquisition-master-matrix.csv` & validation reports |
| **3. Runtime GIS & Reference Assets** | Clipped DEM (`.asc`/`.tif`), candidate GeoJSONs, `official_thresholds.json` (~1–61 MB) | **Docker image** (small GeoJSONs/JSONs) + optional **Mounted Persistent Volume** for DEM | Versioned and validated at build/mount time |
| **4. Operational Mutable State** | `weather_observations`, `collection_runs`, notifications, preferences, chat sessions | **Managed PostgreSQL** (Supabase / Neon / Render Postgres) | Schema migrations (Alembic); automated daily backups |
| **5. Research Docs & Temp Files** | `docs/`, `backend/scripts/`, `backend/tests/` | **Git repository only** (excluded from Docker via `.dockerignore`) | Tracked in version control |

---

## 6. Expected Image-Size Improvements (Estimates)

*(Estimates based on measured `data/` sizes + `python:3.12-slim` base image ~150 MB + Python dependencies ~120 MB; actual compressed/uncompressed Docker layer sizes must be measured with `docker images` after build.)*

| Configuration | `data/` Payload | Estimated Total Image Size | Reduction vs. Current |
|---|---:|---:|---:|
| **Current (`COPY data ./data`, no `.dockerignore`)** | 1,393.4 MB | **~1,680 MB (1.68 GB)** | Baseline |
| **Optimized Option A (Runtime GeoJSONs + clipped DEM `.asc`/`.tif` + `.json`)** | ~61.0 MB | **~330 MB** | **~80% smaller** |
| **Optimized Option B (Runtime GeoJSONs + `.asc` + `.json` only, `.tif` check updated)** | ~42.0 MB | **~310 MB** | **~82% smaller** |
| **Optimized Option C (GeoJSONs/JSONs + `weather.db` in image; DEM on mounted volume/object store)** | ~1.0 MB | **~270 MB** | **~84% smaller** |

---

## 7. Production Configuration & Deployment Risks

- **CORS (`backend/src/api/main.py:58–65`, `config.py:45–53`):** Defaults to `[]` in `CG_ENV=production` unless `CG_CORS_ORIGINS` is set. Must include the exact Vercel production URL (`https://<app>.vercel.app`).
- **Environment Variables (`render.yaml` vs `.env.example`):** `render.yaml` must declare `CG_ADMIN_API_KEY` (`sync: false`) if manual `/api/v1/weather/collect` is used, and `CG_WEATHER_AUTO_COLLECT_ENABLED=true` if background Open-Meteo collection is desired.
- **Health Check:** `/api/v1/health` returns HTTP 200 without probing external services (safe for Render health checks).
- **Render Free Cold Starts & Memory:** 512 MB RAM limit makes `TerrainService` Priority-Flood recomputation risky if `kalu_ganga_terrain_summary.json` cache invalidates on `mtime_ns` mismatch.
- **Production Auth:** `GET /api/v1/notifications*` intentionally returns HTTP 403 in production until JWT/Supabase Auth replaces `X-User-Id`.
- **Logging:** Only Uvicorn access/error logs exist; structured JSON logging is needed for production debugging.

---

## 8. Implementation Sequence

1. **Step 1 (Quick Win):** Add `.dockerignore` and update `backend/Dockerfile` to copy only runtime `backend/src/`, `backend/config.py`, and runtime `data/` files (~1–61 MB).
2. **Step 2 (OOM Prevention):** Update `TerrainService` cache validation so precomputed `kalu_ganga_terrain_summary.json` is not invalidated solely by Docker `COPY` `mtime_ns` changes (use file size + SHA-256 or `--preserve` / build-time warm-up).
3. **Step 3 (Config & Dependencies):** Pin `backend/requirements.txt` and add missing env keys to `render.yaml`.
4. **Step 4 (Persistence):** Provision managed PostgreSQL + Alembic migrations for `weather.db`, notifications, and user preferences.
5. **Step 5 (Auth & Observability):** Integrate JWT/Supabase Auth for `/api/v1/notifications*` and add structured JSON logging + rate limiting.

---

## 9. Reproducible Deployment Verification Commands

Run these commands locally after implementing the Docker changes (no secrets printed):

```powershell
# 1. Build optimized Docker image and inspect size
docker build -f backend/Dockerfile -t climateguard-api:opt .
docker images climateguard-api:opt

# 2. Start container in production mode with restricted CORS
docker run -d --name cg-test -p 8000:8000 `
  -e CG_ENV=production `
  -e CG_CORS_ORIGINS=http://localhost:3000 `
  climateguard-api:opt

# 3. Verify health, info, data availability, and GIS endpoints
curl.exe -s -o $null -w "health:%{http_code}\n" http://127.0.0.1:8000/api/v1/health
curl.exe -s http://127.0.0.1:8000/api/v1/data/availability
curl.exe -s http://127.0.0.1:8000/api/v1/gis/terrain
curl.exe -s http://127.0.0.1:8000/api/v1/gis/rivers

# 4. Verify assessment execution & missing-data handling
curl.exe -s -X POST http://127.0.0.1:8000/api/v1/assessments/flood `
  -H "Content-Type: application/json" `
  -d '{"station_id":"KG-RAT","latitude":6.6828,"longitude":80.4034,"observation_time":"2026-11-29T12:00:00+05:30","provenance_label":"synthetic_test_data"}'

# 5. Verify production auth guard (expect 403) and admin guard (expect 503/403)
curl.exe -s -o $null -w "notif_prod:%{http_code}\n" -H "X-User-Id: dev-user" http://127.0.0.1:8000/api/v1/notifications
curl.exe -s -o $null -w "collect_no_key:%{http_code}\n" -X POST http://127.0.0.1:8000/api/v1/weather/collect

# 6. Test restart behavior and cleanup
docker restart cg-test
curl.exe -s -o $null -w "health_after_restart:%{http_code}\n" http://127.0.0.1:8000/api/v1/health
docker rm -f cg-test
```
