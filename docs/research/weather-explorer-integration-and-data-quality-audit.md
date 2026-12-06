# ClimateGuard AI: Sri Lanka Weather Explorer — End-to-End Integration & Data Quality Audit

**Date:** 2026-12-05  
**Scope:** Live End-to-End Integration, Location Matrix, Boundary Validation, Forecast Integrity, Caching, Frontend UI, Performance, and Regression Audit  
**Status:** Audit Complete (No New Features Added)

---

## 1. Test Environment

- **OS:** Windows (local workstation)
- **Backend:** FastAPI + Uvicorn running at `http://127.0.0.1:8000` (`CG_ENV=development`, Python 3.14.7)
- **Frontend:** Next.js `15.5.29` production build running at `http://localhost:3000`
- **External Upstream Reachability During Audit:**
  - `https://geocoding-api.open-meteo.com/v1/search`: **Reachable** (`HTTP 200 OK`, `28 ms` uncached).
  - `https://api.open-meteo.com/v1/forecast`: **Unreachable from host network** (`urllib` timed out at `15,013 ms`; `httpx.ConnectTimeout` at `27,075 ms`).
- **Browser Audit:** Headless Chromium at `1280x800` (desktop) and `375x812` (mobile).

---

## 2. Live Location Test Matrix (10 Sri Lankan Cities)

All 10 cities were queried live against `GET /api/v1/locations/search` and evaluated by `SriLankaBoundaryValidator`. Because `api.open-meteo.com` timed out at the TCP connect layer on the host network, `GET /api/v1/weather/explore` returned `HTTP 502` (`"Open-Meteo request timed out after 8.0s."`); no results were fabricated.

| City | Search Status | Search Latency (ms) | Results (`is_ambiguous`) | Returned Coordinates (`lat, lon`) | Admin1 | Boundary Status (`admin0_multipolygon`) | Live Explore API Status | Retrieval Timestamp (Search) |
| :--- | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :--- |
| **Colombo** | 200 | 53.9 | 1 (`false`) | `6.93548, 79.84868` | Western Province | `true` | `502` (Upstream timeout 8.0s) | `2026-12-05T11:16:33+05:30` |
| **Kandy** | 200 | 4.9 | 1 (`false`) | `7.29060, 80.63360` | Central Province | `true` | `502` (Upstream timeout 8.0s) | `2026-12-05T11:13:58+05:30` |
| **Galle** | 200 | 4.4 | 5 (`true`) | `6.04610, 80.21030` | Southern Province | `true` | Not probed individually (same upstream) | `2026-12-05T11:14:10+05:30` |
| **Jaffna** | 200 | 5.2 | 1 (`false`) | `9.66845, 80.00742` | Northern Province | `true` | Not probed individually | `2026-12-05T11:14:19+05:30` |
| **Anuradhapura** | 200 | 4.8 | 1 (`false`) | `8.31223, 80.41306` | North Central Province | `true` | Not probed individually | `2026-12-05T11:14:24+05:30` |
| **Trincomalee** | 200 | 4.3 | 2 (`true`) | `8.57780, 81.22890` | Eastern Province | `true` | Not probed individually | `2026-12-05T11:14:26+05:30` |
| **Badulla** | 200 | 4.7 | 5 (`true`) | `6.98020, 81.05770` | Uva Province | `true` | Not probed individually | `2026-12-05T11:14:35+05:30` |
| **Ratnapura** | 200 | 4.6 | 2 (`true`) | `6.68580, 80.40360` | Sabaragamuwa Province | `true` | Not probed individually | `2026-12-05T11:14:45+05:30` |
| **Kurunegala** | 200 | 4.6 | 2 (`true`) | `7.48390, 80.36830` | North Western Province | `true` | Not probed individually | `2026-12-05T11:14:54+05:30` |
| **Kuliyapitiya** | 200 | 4.7 | 1 (`false`) | `7.46880, 80.04010` | North Western Province | `true` | Not probed individually | `2026-12-05T11:15:03+05:30` |

*Note:* Initial uncached Colombo search latency was `28 ms`; subsequent cached lookups were `4.3–5.2 ms` (`is_cached: true`).

---

## 3. Geographic Boundary Testing

Tested `SriLankaBoundaryValidator` with both the full `lka_admin0.geojson` (391-part MultiPolygon) and the 18-vertex `CONSERVATIVE_SL_COASTAL_POLYGON` fallback:

| Test Case | Coordinates (`lat, lon`) | Expected Land? | `admin0_multipolygon` | `admin0` Latency (ms) | Fallback Polygon |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Northern SL (Point Pedro) | `9.8167, 80.2333` | Yes | `true` | 33.91 | `true` |
| Southern SL (Dondra Head) | `5.9260, 80.5910` | Yes | `true` | 32.53 | **`false`** |
| Eastern SL (Kalmunai) | `7.4167, 81.8167` | Yes | `true` | 33.88 | **`false`** |
| Western SL (Negombo) | `7.2083, 79.8358` | Yes | `true` | 33.24 | `true` |
| Coastal SL (Galle Fort) | `6.0260, 80.2170` | Yes | `true` | 33.04 | **`false`** |
| Coastal SL (Chilaw) | `7.5758, 79.7953` | Yes | `true` | 26.94 | `true` |
| Island SL (Mannar Island) | `9.0800, 79.8300` | Yes | `true` | 25.26 | `true` |
| Island SL (Delft / Neduntheevu) | `9.5150, 79.6850` | Yes | `true` | 0.57 | **`false`** |
| Island SL (Kayts / Velanai) | `9.6800, 79.8800` | Yes | `true` | 30.90 | **`false`** |
| Outside SL (Chennai, India) | `13.0827, 80.2707` | No | `false` | 0.00 | `false` |
| Outside SL (Rameswaram, India) | `9.2876, 79.3129` | No | `false` | 0.00 | `false` |
| Sea (SW Indian Ocean) | `6.0000, 79.0000` | No | `false` | 0.00 | `false` |
| Sea (East Bay of Bengal) | `7.0000, 82.5000` | No | `false` | 0.00 | `false` |
| Sea (Gulf of Mannar) | `8.8000, 79.2000` | No | `false` | 0.00 | `false` |

### Boundary Findings
- **`lka_admin0.geojson` mode:** **14/14 (100%)** accurate across all mainland, coastal, island, out-of-country, and ocean points. Lazy GeoJSON load took `325.8 ms` once. Live API rejection of `(6.0, 79.0)` returned `HTTP 400` in `4.5 ms`.
- **Fallback polygon limitation:** Because `backend/Dockerfile` excludes `data/raw/`, production containers without `lka_admin0.geojson` use the 18-vertex fallback, which falsely rejects 5 valid coastal/island locations (Dondra Head, Kalmunai, Galle Fort, Delft Island, Kayts Island).

---

## 4. Forecast Integrity & Consistency Findings

- **Live Comparison Status:** Direct Open-Meteo comparison on the live host could not be completed because `api.open-meteo.com` timed out (`ConnectTimeout`) during the audit window.
- **Verified via Stage 1 Automated Suite (`backend/tests/test_weather_explorer.py`, 11/11 passed):**
  - Exact `24`-hour slice returned from current `Asia/Colombo` hour.
  - `Z` (UTC) timestamps normalized to `+05:30`.
  - Temperature in `°C`, `rain_mm` kept distinct from `precipitation_mm`, wind speed in `km/h` and direction in `0–360°`, WMO weather codes mapped to labels.
  - Missing `precipitation`, `rain`, and `uv_index` preserved as `null` (never coerced to `0.0`).
  - `is_physical_observation: false`, `is_official_warning: false`, and `retrieval_timestamp` preserved.

---

## 5. Cache & Performance Results

- **In-Memory `BoundedTTLCache` Benchmark (500-entry cap):**
  - Inserted `600` entries → final size capped at `500` (LRU eviction verified).
  - Average cache lookup latency (`1,000` iterations): **`3.28 µs`**.
  - Traced memory (`tracemalloc`): **`205.1 KB` current / `205.4 KB` peak** for 500 entries.
- **Live Endpoint Latencies:**
  - Location Search (cold): `28.0 ms` | Location Search (cached): `4.3–5.2 ms`
  - Ocean/Out-of-Country Rejection (`400`): `4.5 ms`
  - Live Explore (`api.open-meteo.com` timeout): `8,058.0 ms` → `HTTP 502` (error not cached)
- **TTL Expiration, Stale-While-Error & Recovery:** Verified in `test_weather_explorer.py` (`test_cache_hit_expiration_and_lru_eviction`); original `retrieval_timestamp` is preserved on both fresh and stale hits.

---

## 6. Frontend Verification (Live Browser Audit)

- **Desktop (`1280x800`) `/weather-explorer`:**
  - HTTP 200 in `497 ms`, heading visible at `1,032 ms`, Leaflet map (`Sri Lanka View` control) ready at `1,330 ms`.
  - **Console Errors:** `0`.
  - **Scientific Disclaimer & Advisories:** Visible disclaimer rendered; `Official Weather Advisories` rendered in a separate card linking to `/warning-centre`.
  - **Search Debounce & Empty/Valid Results:** `"Kandy"` returned `HTTP 200` (`1` result), panned map to Central Province, and updated coordinates. `"ZzzNonexistentCity123"` returned `HTTP 200` (`count: 0`) and displayed the empty-search message cleanly.
  - **Map Click:** Clicking central Sri Lanka updated coordinates (`7.1961°N, 80.5825°E`) and triggered `/api/v1/weather/explore`.
  - **Error State:** Upstream `502` (`Open-Meteo request timed out after 8.0s.`) rendered cleanly in the error banner with a working **Retry** button and no `NaN`/`undefined` text.
- **Mobile (`375x812`) `/weather-explorer`:**
  - `0` horizontal overflow (`overflowItems: []`), all cards stacked cleanly.
  - **Minor Visual Issue:** When scrolled past the map on mobile, Leaflet map tiles/attribution (`z-index: 400`) slightly overlap the sticky top header bar.

---

## 7. Existing Project Regression Results

| Component / Endpoint | Live Result | Latency (ms) |
| :--- | :---: | :---: |
| `GET /api/v1/health` | `HTTP 200` | 8.3 |
| `GET /api/v1/weather/summary` | `HTTP 200` | 576.4 |
| `GET /api/v1/weather/status` | `HTTP 200` | 267.7 |
| `GET /api/v1/warnings/summary` | `HTTP 200` | 4.3 |
| `GET /api/v1/gis/study-area` | `HTTP 200` | 6.2 |
| `POST /api/v1/assessments/flood` | `HTTP 200` | 5.0 |
| `POST /api/v1/assessments/landslide` | `HTTP 200` | 4.6 |
| Frontend `/`, `/risk-map`, `/flood-assessment`, `/landslide-assessment`, `/warning-centre` | All loaded (`0` console errors, `0` `NaN`/`undefined`) | 906–2,527 ms |

---

## 8. Issues Requiring Remediation

1. **Critical (External Network / Environment):** `https://api.open-meteo.com/v1/forecast` timed out (`ConnectTimeout`) from this host environment, preventing live forecast population during the audit. Verify outbound firewall/DNS/IPv6 routing to `api.open-meteo.com` in the target deployment environment (Render/cloud) before release.
2. **Medium (Docker Boundary Coverage):** `backend/Dockerfile` excludes `data/raw/`, which forces production containers to use the 18-vertex fallback polygon that rejects valid coastal/island locations (Dondra Head, Kalmunai, Galle Fort, Delft, Kayts). *Remediation:* Copy a lightweight simplified `lka_admin0` boundary into `data/geo/` and include it in `backend/Dockerfile` in a future change.
3. **Minor (Mobile Z-Index):** On `375x812` mobile viewports, Leaflet's internal panes (`z-index: 400`) overlap the sticky top bar when scrolling. *Remediation:* Raise the sticky header `z-index` (e.g. `z-[500]`) or isolate the map container with `isolate`.

---

## 9. Final Readiness Assessment

- **Code & Architecture Readiness:** **Ready** (all 150 backend tests, 3 frontend unit tests, `tsc --noEmit`, `next lint`, and `next build` pass; all regression checks pass; error handling and scientific safeguards behave honestly under upstream failure).
- **Production Deployment Readiness:** **Conditionally Ready** — pending (1) verifying outbound connectivity to `api.open-meteo.com` from the production host, and (2) bundling a lightweight Sri Lanka Admin-0 boundary in `data/geo/` for Docker deployments.
