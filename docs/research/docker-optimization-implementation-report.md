# ClimateGuard AI: Phase 1 Docker Optimization Implementation Report

**Project Root:** `D:\ClimateGuard AI`  
**Implementation Date:** 2026-11-29  
**Reference Plan:** `docs/research/deployment-optimization-and-readiness-report.md`

---

## 1. Files Changed

| File | Change Type | Summary |
|---|---|---|
| `.dockerignore` | **Created** | Excludes `.git/`, `.venv/`, `.venv-gis/`, `frontend/`, `docs/`, `backend/scripts/`, `backend/tests/`, caches, and all `data/` except the 9 runtime-required files. |
| `backend/Dockerfile` | **Modified** | Replaced `COPY backend ./backend` and `COPY data ./data` with explicit `COPY` statements for `backend/config.py`, `backend/src`, and the 9 runtime-required `data/` files. |
| `backend/src/gis/terrain_service.py` | **Modified** | Added `_compute_file_sha256` and content-based SHA-256 + inspection-metadata cache validation (`cache_dem_sha256`), eliminating false cache invalidations when `mtime_ns` changes during Docker `COPY` (while preserving backward compatibility with legacy `mtime_ns`-only v2 caches). |
| `backend/tests/test_geospatial_integration.py` | **Modified** | Added `os.utime` assertion to `test_terrain_cache_invalidation_and_granular_quality_labels` verifying that `mtime_ns` changes do not invalidate a SHA-256-validated cache. |
| `docs/research/docker-optimization-implementation-report.md` | **Created** | This implementation and verification report. |

---

## 2. Docker Image Size & Build Status

- **Docker Build Limitation:** Docker CLI (`Docker version 29.7.2, build a7dcaa6`) is installed, but the Docker Desktop Linux Engine daemon was **not running** (`open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified`). Therefore, an actual `docker build` could not be executed in this session.
- **Estimated Payload Comparison (based on measured `data/` file sizes):**
  - **Before:** `COPY data ./data` bundled **1,393.40 MB** of `data/` (estimated total image size **~1,680 MB**).
  - **After:** Explicit allowlist bundles **61.00 MB** of `data/` (estimated total image size **~330 MB**, a **~95.6% reduction in `data/` payload** and **~80% estimated reduction in total image size**).

---

## 3. Exact Runtime Datasets Included vs. Excluded

### Included Runtime Allowlist (9 files, ~61.00 MB total)
1. `data/weather.db` (`0.41 MB`)
2. `data/geo/kalu_ganga_basin.geojson` (`0.003 MB`)
3. `data/reference/official_thresholds.json` (`0.004 MB`)
4. `data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson` (`0.47 MB`)
5. `data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson` (`0.11 MB`)
6. `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc` (`41.032 MB`)
7. `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc.meta.json` (`<0.001 MB`) *(Note: actual filename on disk is `.asc.meta.json`, matching `SpatialTerrainProcessor.load_ascii_grid`)*
8. `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.tif` (`18.958 MB`) *(retained because `DataCatalog` and `AssessmentService` check `.tif` existence)*
9. `data/geo/dem/kalu_ganga_terrain_summary.json` (`0.014 MB`)

### Excluded Research / Offline Datasets (~1,332.40 MB total)
- `data/raw/administrative_boundaries/` (`592.59 MB`) & `data/processed/administrative_boundaries/` (`47.46 MB`)
- `data/geo/rivers/raw/` (`447.60 MB`) & `data/geo/watersheds/raw/` (`116.67 MB`)
- `data/geo/dem/Copernicus_DSM_COG_10_N06_00_E079_00_DEM.tif` & `E080_00_DEM.tif` (`48.30 MB`)
- `data/raw/worldcover_2021/` & `data/processed/worldcover_2021/` (`34.66 MB`)
- `data/raw/chirps_v3/` & `data/processed/chirps_v3/` (`27.91 MB`)
- `data/raw/soilgrids/` & `data/processed/soilgrids/` (`11.34 MB`)
- `data/raw/desinventar/` & `data/processed/desinventar/` (`3.86 MB`)
- `data/raw/geology/` & `data/processed/geology/` (`1.23 MB`)
- `data/raw/official_reference/` (`0.65 MB`) & `data/manifests/` (`0.11 MB`)

---

## 4. Terrain Cache Behavior Before vs. After

- **Before (`backend/src/gis/terrain_service.py`):** `refresh_terrain_cache()` required `cached.get("cache_dem_mtime_ns") == dem_stat.st_mtime_ns`. Copying files into a Docker image resets `mtime_ns`, invalidating `kalu_ganga_terrain_summary.json` and triggering an expensive `1,980 × 2,880` Priority-Flood + D8 + TWI recomputation on first request.
- **After:**
  - Newly written caches store `"cache_dem_sha256"` alongside `"cache_dem_size"`, `"cache_dem_file"`, and `"inspection"` dimensions (`width`, `height`, `crs`).
  - When `"cache_dem_sha256"` is present, validation compares SHA-256 + file size + metadata and **ignores `mtime_ns`**.
  - Legacy v2 caches on disk without `"cache_dem_sha256"` still fall back to `cache_dem_mtime_ns == dem_stat.st_mtime_ns` so existing local caches are preserved without modifying `data/`.
  - Note: To populate `"cache_dem_sha256"` inside a freshly built Docker image (or before deployment), run `TerrainService().refresh_terrain_cache()` once during image build or locally if desired.

---

## 5. Verification & Regression Test Results

### Pytest Suite (Python 3.14.7, pytest 9.2.0)
- `python -m pytest tests --ignore=tests/test_assistant.py -q`: **125 passed in 29.75s** (0 failed, 0 skipped), including the new `os.utime` cache-preservation assertion in `test_geospatial_integration.py`.
- `$env:OLLAMA_TIMEOUT_SECONDS="2"; python -m pytest tests/test_assistant.py -q`: **12 passed in 6.38s** (0 failed, 0 skipped).
- **Total:** **137 passed**.

### API Functional Regression (`fastapi.testclient.TestClient`)
- `GET /api/v1/health` -> **HTTP 200** (`33.0 ms`)
- `GET /api/v1/data/availability` -> **HTTP 200** (`46.4 ms`)
- `POST /api/v1/assessments/flood` -> **HTTP 200** (`6.4 ms`)
- `POST /api/v1/assessments/landslide` -> **HTTP 200** (`6.1 ms`)
- `POST /api/v1/assessments/combined` -> **HTTP 200** (`3.7 ms`)
- `GET /api/v1/gis/study-area` -> **HTTP 200** (`3.5 ms`)
- `GET /api/v1/gis/terrain` -> **HTTP 200** (`4.7 ms`, cache hit, `quality=SOURCE_VERIFIED_UNVALIDATED_HYDROLOGY`)
- `GET /api/v1/gis/rivers` -> **HTTP 200** (`19.7 ms`)
- `GET /api/v1/gis/watershed` -> **HTTP 200** (`4.4 ms`)
- `GET /api/v1/weather/summary` -> **HTTP 200** (`401.4 ms`)
- `GET /api/v1/weather/status` -> **HTTP 200** (`251.1 ms`)
- `GET /api/v1/warnings/summary` -> **HTTP 200** (`3.1 ms`)
- `GET /api/v1/warnings/sources` -> **HTTP 200** (`3.6 ms`)
- Production mode (`CG_ENV=production`): `GET /api/v1/notifications` -> **HTTP 403**, `GET /docs` -> **HTTP 404**.

---

## 6. Remaining Deployment Blockers

1. **Docker Build Verification Pending:** Start Docker Desktop and run the build/container checks below to confirm actual image size and container runtime behavior.
2. **Production User Auth (P0):** Notification endpoints return HTTP 403 in `CG_ENV=production` until JWT / Supabase Auth replaces `X-User-Id`.
3. **Ephemeral Persistence (P1):** `data/weather.db` (SQLite) and in-memory `NotificationService` / `AssistantService` state reset on Render Free redeploys until migrated to PostgreSQL.
4. **Legacy Terrain Cache SHA-256:** The pre-existing `data/geo/dem/kalu_ganga_terrain_summary.json` on disk was not modified; when copied into Docker, its first request will recompute once unless `cache_dem_sha256` is populated or warmed during `docker build`.

### Verification Commands (Run Once Docker Desktop Is Running)
```powershell
docker build -f backend/Dockerfile -t climateguard-api:opt .
docker images climateguard-api:opt
docker run -d --name cg-test -p 8000:8000 -e CG_ENV=production -e CG_CORS_ORIGINS=http://localhost:3000 climateguard-api:opt
curl.exe -s http://127.0.0.1:8000/api/v1/health
curl.exe -s http://127.0.0.1:8000/api/v1/gis/terrain
docker rm -f cg-test
```

---

## 7. Rollback Instructions

To revert Phase 1 Docker and terrain-cache changes without affecting datasets:
```powershell
Remove-Item -Force "D:\ClimateGuard AI\.dockerignore"
git checkout -- backend/Dockerfile backend/src/gis/terrain_service.py backend/tests/test_geospatial_integration.py
```
