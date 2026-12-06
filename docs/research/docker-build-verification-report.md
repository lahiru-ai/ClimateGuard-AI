# ClimateGuard AI: Phase 1 Docker Build & Deployment Verification Report

**Project Directory:** `D:\ClimateGuard AI`  
**Verification Date:** 2026-12-02  
**Overall Status:** **PASS** *(Integrated Docker build, API regression, production security/scientific-integrity checks, and post-optimization cold-start memory benchmark passed: peak container memory reduced from **997.00 MiB** to **365.10 MiB**, within Render Free's 512 MiB limit)*

---

## 1. Docker Environment Status

- **Docker CLI & Engine:** Running (`Docker version 29.7.2`, Server `29.7.2`, context `desktop-linux`, `windows/amd64`).
- **Disk Space:** `C:` **59.41 GB** free; `D:` **137.15 GB** free.

---

## 2. Dockerfile Modification & Dependency Installation

- **Dockerfile Change (`backend/Dockerfile` line 11):**
  Updated dependency installation command to:
  ```dockerfile
  RUN pip install --no-cache-dir --retries 10 --timeout 120 -r backend/requirements.txt
  ```
- **Dependency Installation Result:** **SUCCESS** in `527.3s` (no pinned versions changed). Installed packages include `fastapi-0.165.0`, `uvicorn-0.55.0`, `pydantic-2.14.4`, `pydantic_core-2.50.5`, `numpy-2.5.5`, `requests-2.34.2`, `httpx-0.29.0`, `pytest-9.2.0`, `starlette-1.10.0`, `anyio-4.16.0`, `opentelemetry-api-1.45.3`.
- **Docker Build Result:** **SUCCESS** (`BUILD_EXIT_CODE=0`, total build duration **`535.25s`**). Initial build context transfer was `10.45 kB`.

---

## 3. Actual Image Size & Layer Inspection

- **Image Tag:** `climateguard-ai:phase1`
- **Image ID:** `sha256:2576680be93feeb1974d622d26e2d2095db14eccd9a0584506af95312b2c415a` (`2576680be93f`)
- **Layers:** `18`
- **Local Uncompressed Disk Usage (`docker images`):** **`420 MB`**
- **Compressed Content Size (`docker image inspect`):** **`112 MB`** (`111,906,543 bytes`)
- **Comparison vs. Prior Estimate:** Local uncompressed size (`420 MB`) is ~90 MB above the earlier rough estimate (`~330 MB`) due to `python:3.12-slim` + `numpy 2.5.5` + `fastapi`/`opentelemetry` layer sizes, while still achieving a **~75% reduction** from the unoptimized `~1,680 MB` baseline.

---

## 4. Runtime Dataset Inventory & Excluded Dataset Verification

Verified inside the built image via `docker run --rm climateguard-ai:phase1 sh -c "du -sh /app/data && find /app/data -type f | sort"`:

- **Total `/app/data` Size:** **`62 MB`** (down from `1,393.40 MB` on host).
- **Exact Files Included (9 allowlisted files only):**
  1. `/app/data/weather.db`
  2. `/app/data/geo/kalu_ganga_basin.geojson`
  3. `/app/data/reference/official_thresholds.json`
  4. `/app/data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson`
  5. `/app/data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson`
  6. `/app/data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc`
  7. `/app/data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc.meta.json`
  8. `/app/data/geo/dem/kalu_ganga_copernicus_glo30_clipped.tif`
  9. `/app/data/geo/dem/kalu_ganga_terrain_summary.json`
- **Excluded Datasets:** Confirmed `data/raw/*`, `data/processed/*`, `data/geo/rivers/raw/*`, `data/geo/watersheds/raw/*`, unclipped DEM tiles, and `data/manifests/*` (~1,332.4 MB) are **absent** from `/app/data`.

---

## 5. Container Startup & Health Verification

- **Command:** `docker run -d --rm -p 8000:8000 --name climateguard-test climateguard-ai:phase1`
- **Container Logs:**
  ```text
  INFO:     Started server process [7]
  INFO:     Waiting for application startup.
  INFO:     Application startup complete.
  INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
  ```
- **Health Endpoint (`GET http://localhost:8000/api/v1/health`):** **HTTP 200**
  ```json
  {"application_name":"ClimateGuard AI Research API","application_version":"0.7.0-prototype","api_status":"ok","environment":"production","timestamp":"2026-12-02T22:03:41.899621+05:30","operational":true,"external_services_checked":false,"note":"Internal API process is operational. External weather/DEM services are not probed by /health."}
  ```
- **Container Resource Usage (`docker stats --no-stream`):**
  - Memory: **`44.59 MiB`** (`0.77%` of `5.651 GiB` limit)
  - CPU: `0.19%`, PIDs: `13`
- **Cleanup:** Container stopped cleanly via `docker stop climateguard-test`.

---

## 6. In-Container API Regression Results

Tested against a fresh `climateguard-ai:phase1` container (`docker run -d --rm -p 8000:8000 --name climateguard-reg-test -e CG_CORS_ORIGINS=http://localhost:3000 climateguard-ai:phase1`):

| # | Method & Endpoint | HTTP Status | Latency (ms) | Result | Key Observed Response |
|---|---|---:|---:|---|---|
| 1 | `GET /api/v1/health` | 200 | 71.4 | **PASS** | `api_status=ok`, `environment=production` |
| 2 | `GET /api/v1/data/availability` | 200 | 42,918.3 | **PASS** | Valid JSON; triggered one-time DEM cache recomputation (legacy `kalu_ganga_terrain_summary.json` lacked `cache_dem_sha256`) |
| 3 | `POST /api/v1/assessments/flood` | 200 | 6.7 | **PASS** | `risk_category=Elevated`, `evidence_quality=Low`, `is_official_warning=False`, `provisional_composite_index=0.5667` |
| 4 | `POST /api/v1/assessments/landslide` | 200 | 6.5 | **PASS** | `risk_category=Elevated`, `evidence_quality=Low`, `is_official_warning=False`, `provisional_composite_index=0.6083` |
| 5 | `POST /api/v1/assessments/combined` | 200 | 6.1 | **PASS** | `flood=Elevated`, `landslide=Elevated`, `cross_engine_consistency.is_consistent=True` |
| 6 | `GET /api/v1/gis/study-area` | 200 | 5.3 | **PASS** | `features=5` (approximate AOI GeoJSON) |
| 7 | `GET /api/v1/gis/terrain` (1st) | 200 | 4.6 | **PASS** | `dem_available=True`, `terrain_data_quality=SOURCE_VERIFIED_UNVALIDATED_HYDROLOGY`, `hydrology_validated=False` |
| 8 | `GET /api/v1/gis/terrain` (2nd) | 200 | 3.6 | **PASS** | Identical `processing_timestamp=2026-12-02T22:10:23.193607+05:30` (cached, zero recomputation) |
| 9 | `GET /api/v1/gis/rivers` | 200 | 30.9 | **PASS** | `river_network_available=True`, `is_verified_river_geometry=False` |
| 10 | `GET /api/v1/gis/watershed` | 200 | 7.0 | **PASS** | `watershed_boundary_verified=False`, `candidate_watershed_available=True` |
| 11 | `GET /api/v1/weather/summary` | 200 | 417.3 | **PASS** | `stations=9` |
| 12 | `GET /api/v1/weather/status` | 200 | 179.4 | **PASS** | `freshness=stale` (honest staleness reporting for stored `weather.db`) |
| 13 | `GET /api/v1/warnings/summary` | 200 | 3.4 | **PASS** | `total_records=0` |
| 14 | `GET /api/v1/warnings/sources` | 200 | 3.0 | **PASS** | `sources=4` |
| 15 | `GET /api/v1/notifications` (`X-User-Id`) | 403 | 10.7 | **PASS (Auth Guard)** | Blocked in `CG_ENV=production` (`X-User-Id` rejected) |
| 16 | `POST /api/v1/weather/collect` (no key) | 503 | 19.9 | **PASS (Admin Guard)** | Disabled when `CG_ADMIN_API_KEY` is not configured |

- **Container Logs & Memory:** `docker logs climateguard-reg-test` showed zero Python exceptions and zero missing-file errors. Post-terrain-processing memory usage (`docker stats --no-stream`) was **`116.7 MiB`** (`2.02%` of `5.651 GiB`).
- **Cleanup:** Container stopped and auto-removed via `docker stop climateguard-reg-test`.

---

## 7. Remaining Phase 2+ Items (Non-Blockers for Phase 1 Docker Verification)

1. **Pre-populate `cache_dem_sha256` (Optional Optimization):** Refreshing `data/geo/dem/kalu_ganga_terrain_summary.json` with `cache_dem_sha256` (or warming it during `docker build`) will eliminate the one-time `42.9s` cold recomputation on first `/api/v1/data/availability` or `/api/v1/gis/terrain` call.
2. **Production Auth & Persistence:** Replace `X-User-Id` (HTTP 403 in production) with JWT/Supabase Auth and migrate `data/weather.db` + in-memory notification/assistant state to PostgreSQL.

---

## 8. Docker Runtime Performance, Concurrency and Persistence Verification

### Test Environment & Image Identity
- **Image Tested:** `climateguard-ai:phase1`
- **Image ID:** `sha256:2576680be93feeb1974d622d26e2d2095db14eccd9a0584506af95312b2c415a`
- **Cache Path Inspected (`backend/src/gis/terrain_service.py`):** `/app/data/geo/dem/kalu_ganga_terrain_summary.json` (DEM: `/app/data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc`, `2,880 × 1,980`)

### Test A: Cold-Start Terrain Cache Generation
- **Container Startup Duration (to `/api/v1/health` HTTP 200):** **`1.121s`**
- **Cold Terrain Generation Duration (`GET /api/v1/gis/terrain`, with pre-existing cache removed):** **`29,301.9 ms` (`29.30s`)**, HTTP 200, `terrain_data_quality=SOURCE_VERIFIED_UNVALIDATED_HYDROLOGY`, `processing_timestamp=2026-12-02T22:14:26.119249+05:30`
- **Memory & CPU Observations (15 `docker stats` samples during processing):**
  - **Peak Observed Memory:** **`997.00 MiB`** *(exceeds Render Free 512 MiB RAM limit)*
  - **Final Settled Memory:** **`127.20 MiB`**
  - **Peak CPU:** **`100.05%`**
- **Logs:** `18` log lines, zero Python tracebacks or missing-file errors (`has_traceback=False`).

### Test B: Repeated Sequential Terrain Requests (10 Calls)
- **Statuses:** 10/10 HTTP 200
- **Latencies:** `min=1.92 ms`, `median=2.61 ms`, `avg=10.35 ms`, `max=27.22 ms`
- **Cache Reuse:** `Timestamps consistent=True` (`2026-12-02T22:14:26.119249+05:30` across all 10 calls; zero recomputation).

### Test C: Controlled Concurrent Requests
- **Concurrency = 2:** `statuses=[200, 200]`, `durations_ms=[4.27, 3.25]`, `peak_mem=127.40 MiB`, `peak_cpu=0.18%`
- **Concurrency = 4:** `statuses=[200, 200, 200, 200]`, `durations_ms=[4.06, 5.09, 5.01, 5.35]`, `peak_mem=127.40 MiB`, `peak_cpu=0.19%`

### Test D: Container Restart & Recreation Persistence
- **Initial Cold Generation (`climateguard-stress-d`):** HTTP 200 in `30,087.57 ms`, `ts=2026-12-02T22:15:02.230705+05:30`
- **Scenario 1 — Container Restart (`docker restart`, same container):** HTTP 200 in **`39.47 ms`**, `ts=2026-12-02T22:15:02.230705+05:30`, **`cache_reused=True`** (container writable layer persisted the SHA-256-validated cache).
- **Scenario 2 — Container Recreation (`docker rm -f` + new container, no volume):** HTTP 200 in **`27,018.29 ms`**, `ts=2026-12-02T22:15:38.700969+05:30`, **`recomputed=True`** (new container lost writable layer and fell back to the image-bundled legacy cache whose `mtime_ns` mismatched).
- **Storage Layer Distinction:**
  - *Image-bundled source data:* Read-only image layers (`kalu_ganga_copernicus_glo30_clipped.asc`, `weather.db` seed, GeoJSONs) shared across all containers from `climateguard-ai:phase1`.
  - *Container-writable generated cache:* Runtime-updated `kalu_ganga_terrain_summary.json` and `weather.db` writes live in the container's ephemeral writable layer—surviving `docker restart`, but lost on `docker rm` / container recreation.
  - *Persistent Docker volume / managed DB:* External storage mounted at runtime (or PostgreSQL) that survives both container recreation and image rebuilds.

### Limitations & Cleanup Confirmation
- **Critical Memory Limitation:** Cold Priority-Flood + D8 + TWI recomputation peaks at **`997.00 MiB`**, which will OOM on a 512 MiB Render Free instance unless `kalu_ganga_terrain_summary.json` is pre-populated with `cache_dem_sha256` before/during image build.
- **Cleanup:** All temporary test containers (`climateguard-stress-a`, `climateguard-stress-d`, `climateguard-stress-d2`) and temporary test scripts were removed; `climateguard-ai:phase1` and all host datasets/databases remain intact.

---

## 9. Integrated Post-Optimization Docker Verification (2026-12-05)

After implementing all three terrain memory optimizations (`calculate_flow_accumulation` NumPy wave, `_load_ascii_grid` streaming `np.fromstring`, and `TerrainService.refresh_terrain_cache` early `del` lifecycle), `climateguard-ai:phase1` was rebuilt and verified end-to-end.

### Rebuilt Image Identity & Size
- **Build Result:** `BUILD_EXIT_CODE=0`, duration **`8.99 s`** (cached `pip install` layer)
- **Image ID:** `sha256:c2e0641f98d38f0cb0b6b4672abf08f4f051e17d001c70ceb67d72a8631ee070` (`c2e0641f98d3`)
- **Size:** **`420 MB`** local disk usage, **`112 MB`** (`111,908,463` bytes) compressed content size, `18` layers, `/app/data` = **`62 MB`** (9 allowlisted runtime files only).

### Cold-Start Container Memory vs. 997 MiB Baseline
*(Measured via `docker stats --no-stream` on a fresh container with `/app/data/geo/dem/kalu_ganga_terrain_summary.json` removed before the first request; distinct from host `tracemalloc` component benchmarks.)*

| Metric | Original Docker Baseline | Integrated Optimized Image | Change |
|---|---:|---:|---:|
| **Container Startup (`/health`)** | `1.121 s` | `2.145 s` | Healthy (`ok`, `production`) |
| **Cold Terrain Duration** | `29.30 s` | `35.09 s` (`35,091.73 ms`) | Normal variance under stats polling |
| **Peak Container Memory (`docker stats`)** | **`997.00 MiB`** | **`365.10 MiB`** | **-631.90 MiB (-63.4%)** |
| **Final Settled Memory** | `127.20 MiB` | `256.10 MiB` (`261.20 MiB` under 4x concurrency) | Within 512 MiB limit |
| **Peak CPU** | `100.05%` | `100.07%` | Single-core CPU-bound |
| **Generated Cache SHA-256** | N/A (legacy) | `True` (64-char hex) | Active |

*(For reference, Python `tracemalloc` component-level peak on the full `refresh_terrain_cache()` pipeline was `363.90 MiB`, closely matching the `365.10 MiB` container RSS peak.)*

### Sequential & Concurrent Cached Terrain Performance
- **10 Sequential Requests (`GET /api/v1/gis/terrain`):** 10/10 HTTP 200; `min=2.24 ms`, **`median=4.44 ms`**, `avg=7.43 ms`, `max=27.49 ms`; `ts_consistent=True` (`2026-12-05T10:21:28.609286+05:30`).
- **Concurrency = 2:** `[200, 200]`, `[6.27, 6.89] ms`, `peak_mem=261.20 MiB`, `peak_cpu=0.23%`.
- **Concurrency = 4:** `[200, 200, 200, 200]`, `[4.61, 5.83, 6.08, 6.23] ms`, `peak_mem=261.20 MiB`, `peak_cpu=0.17%`.

### API Regression, Scientific Integrity & Production Security
- **All 13 API Endpoints:** `GET /health` (`3.5 ms`), `GET /data/availability` (`14.6 ms`), `POST /assessments/flood` (`4.8 ms`, `is_official_warning=False`), `POST /assessments/landslide` (`16.9 ms`, `is_official_warning=False`), `POST /assessments/combined` (`29.5 ms`), `GET /gis/study-area` (`4.2 ms`), `GET /gis/terrain` (`25.4 ms`, `hydrology_validated=False`), `GET /gis/rivers` (`33.2 ms`, `is_verified_river_geometry=False`), `GET /gis/watershed` (`5.4 ms`, `watershed_boundary_verified=False`), `GET /weather/summary` (`372.0 ms`), `GET /weather/status` (`162.5 ms`), `GET /warnings/summary` (`4.4 ms`), `GET /warnings/sources` (`3.0 ms`) — all **HTTP 200**.
- **Production Security Guards:** `GET /api/v1/notifications` (`X-User-Id`) -> **HTTP 403**; `POST /api/v1/weather/collect` (no key) -> **HTTP 503**; `GET /docs` -> **HTTP 404** (Swagger disabled in production).
- **Logs & Cleanup:** `34` log lines, `has_traceback=False`; test container removed cleanly.
