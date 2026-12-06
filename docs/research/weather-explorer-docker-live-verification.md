# ClimateGuard AI: Weather Explorer Docker Live Verification Report

**Date:** 2026-12-05  
**Image:** `climateguard-api-remediation-test:latest`  
**Exact Image ID:** `sha256:81d6d57863023418546ae1fd2f7df735876d7780714b3b0c4201dee4cf336119`  
**Container Name (Temporary, Cleaned Up):** `climateguard-live-verify`  

---

## 1. Container Configuration (Non-Secret)

- **Port Mapping:** `18000:8000`
- **Environment Variables:** `CG_ENV=production`, `CG_CORS_ORIGINS=http://localhost:3000`, `PORT=8000` (defaults from `backend/Dockerfile`)
- **Startup Time to `/api/v1/health` HTTP 200:** `2,596.9 ms` (`2.60 s`)
- **Startup Logs:** Clean Uvicorn startup (`Application startup complete`); zero missing-file errors or exceptions.

---

## 2. Live Open-Meteo Connectivity & Explore API Validation

- **Direct In-Container Probe (`https://api.open-meteo.com/v1/forecast` for `6.9271, 79.8612`):**
  - `HTTP 200`, `3,099.5 ms`, `48` hourly records returned.
- **Container Endpoint (`GET /api/v1/weather/explore?latitude=6.9271&longitude=79.8612&forecast_hours=24`):**
  - **Status:** `HTTP 200` (`932.1 ms` uncached)
  - **Coordinates:** Requested `(6.9271, 79.8612)` → Grid `(6.95, 79.85)`
  - **Boundary Mode:** `admin0_simplified_multipolygon` (`is_verified_boundary: true`) — confirming the packaged simplified Admin-0 GeoJSON is loaded instead of the coarse 18-vertex fallback.
  - **Timezone:** `Asia/Colombo` (`+05:30`, first hour `2026-12-05T11:00:00+05:30`)
  - **Hourly Records:** `24`
  - **Units:** `°C`, `mm` (distinct `precipitation_mm` and `rain_mm`), `km/h`, `degrees`, `%`, `m`, `WMO 4677 code`, `index`.
  - **Provenance & Flags:** `is_physical_observation: false`, `is_official_warning: false`, `attribution: "Weather data by Open-Meteo.com (CC-BY 4.0)"`, `retrieval_timestamp: "2026-12-05T11:48:31.731556+05:30"`.
  - **Sample Hour 0 (Live):** `30.4 °C`, feels like `36.2 °C`, `0.0 mm` rain, `29.0%` precip prob, `WMO 2` ("Partly cloudy"), `11.7 km/h` wind at `20.0°`, `34.9 km/h` gusts, `79.0%` cloud cover, `23,020 m` visibility, `6.45` UV index.

---

## 3. Cache, Retry, Null Preservation & Stale-Flag Verification

- **Live Cache Hit (2nd equivalent request):** `HTTP 200`, `5.1 ms`, `is_cached: true`, `is_stale: false`, `retrieval_timestamp` preserved identically.
- **20 Repeated Requests:** `min = 2.4 ms`, `max = 6.6 ms`, `avg = 3.4 ms`.
- **In-Container Retry / Error / Stale / Null Verification:**
  - Transient `ReadTimeout` retried once (`attempts = 2`) and succeeded; `None` precipitation preserved as `null`.
  - Upstream `HTTP 503` raised `ExplorerUpstreamError` without caching (`cache.size() == 0`).
  - Expired fresh TTL + upstream `503` served stale-while-error entry with `is_cached: true`, `is_stale: true`, and preserved original `retrieval_timestamp`.

---

## 4. Resource Measurements

| Phase | Memory Usage (`docker stats --no-stream`) | Latency / Timing |
| :--- | :--- | :--- |
| After container startup (`/health` ready) | `63.71 MiB` (1.10% of Docker host) | `2,596.9 ms` startup |
| After 1st live `/weather/explore` (loads `lka_admin0_simplified.geojson`) | `75.09 MiB` | `932.1 ms` |
| After 20 repeated `/weather/explore` requests | `74.83 MiB` | `3.4 ms` avg (`2.4–6.6 ms`) |

*Assessment:* Under this limited single-user test, container memory peaked at `75.09 MiB`, well within Render Free Tier's `~512 MiB` budget. This local test does **not** establish multi-user production stability under sustained load.

---

## 5. Regression Results (Inside Production Container)

| Endpoint | HTTP Status | Latency (ms) |
| :--- | :---: | :---: |
| `GET /api/v1/health` | `200` | `2.9` |
| `GET /api/v1/weather/summary` | `200` | `325.7` |
| `GET /api/v1/weather/status` | `200` | `161.3` |
| `GET /api/v1/gis/study-area` | `200` | `10.3` |
| `GET /api/v1/warnings/summary` | `200` | `3.7` |
| `POST /api/v1/assessments/flood` | `200` | `3.0` |
| `POST /api/v1/assessments/landslide` | `200` | `2.8` |

---

## 6. Cleanup & Remaining Deployment Limitations

- **Cleanup:** Temporary container `climateguard-live-verify` was stopped and removed (`docker rm -f climateguard-live-verify`).
- **Remaining Limitations:**
  1. Render cloud deployment has not been executed; outbound connectivity from Render's production network to `api.open-meteo.com` and `geocoding-api.open-meteo.com` remains unverified until deployment.
  2. Local single-container memory (`75.09 MiB`) does not measure long-running memory growth under concurrent production traffic or cold-start behavior on Render Free Tier.
