# Day 15: Automated Weather Data Integration Report

**Date:** 2026-11-26  
**Status:** Implemented & Verified (Offline Unit/Integration Suite + Build/Typecheck/Lint)

---

## 1. Architecture Changes
ClimateGuard AI's weather pipeline has been connected end-to-end without duplicating existing collectors, feature engineers, or risk engines:

```text
OpenMeteoCollector (https://api.open-meteo.com/v1/forecast)
  └─▶ WeatherService.validate_and_split_payload()
        ├── Past/Current (obs_dt <= current_hour, is_forecast=0)
        └── Future Forecast (obs_dt > current_hour, is_forecast=1)
              └─▶ SQLiteWeatherRepository (WeatherRepository ABC)
                    └─▶ WeatherService.build_station_features()
                          └─▶ CausalFeatureEngineer -> FeatureVector
                                └─▶ AssessmentService.assess_{flood,landslide,combined}_automatic()
                                      ├── FloodRiskEngine
                                      └── LandslideRiskEngine
```

- **Non-blocking Scheduler:** `WeatherBackgroundScheduler` runs as an `asyncio.Task` inside FastAPI's `lifespan` ([`main.py`](file:///d:/ClimateGuard%20AI/backend/src/api/main.py)) using `asyncio.to_thread(...)` so startup and HTTP requests are never blocked.

---

## 2. Weather Variables & Reference Locations
- **Endpoint:** `https://api.open-meteo.com/v1/forecast`
- **Query Parameters:** `timezone=Asia/Colombo`, `past_days=3`, `forecast_days=2`, `precipitation_unit=mm`, `temperature_unit=celsius`
- **Hourly Variables:** `precipitation`, `rain`, `soil_moisture_0_to_1cm`, `soil_moisture_1_to_3cm`, `soil_moisture_3_to_9cm`, `soil_moisture_9_to_27cm`, `temperature_2m`
- **Stations:** All 9 configured Kalu Ganga reference locations in `KEY_MONITORING_STATIONS` (`KG-RAT`, `KG-ELL`, `KG-PUT`, `KG-MIL`, `KG-MAG`, `KG-KAL`, `KG-PEL`, `KG-KUR`, `KG-ELA`). These remain explicitly labelled as approximate locality reference points, not verified physical rain gauges.

---

## 3. Collection Frequency & Storage
- **Collection Interval:** Configurable via `CG_WEATHER_COLLECTION_INTERVAL_MINUTES` (default: `60` minutes; `CG_WEATHER_AUTO_COLLECT_ENABLED=true`).
- **Storage:** `SQLiteWeatherRepository` ([`weather_repository.py`](file:///d:/ClimateGuard%20AI/backend/src/data/weather_repository.py)) implements the `WeatherRepository` ABC (`data/weather.db` locally) with tables:
  - `weather_observations` with `UNIQUE(station_id, observation_timestamp)` and `CHECK (is_synthetic IN (0, 1))`
  - `collection_runs`
  - `station_collection_logs`
- **Synthetic Data Guard:** `upsert_observations` raises `ValueError` if `is_synthetic=True`.
- **Render Persistence Note:** Render's free-tier filesystem is ephemeral; for multi-restart persistence, implement `WeatherRepository` against managed PostgreSQL (e.g., Supabase/Neon free tier).

---

## 4. Rainfall Calculations & Data-Quality Safeguards
- **Causal Rolling Windows:** `CausalFeatureEngineer._rolling_sum` computes backward-looking sums over `1h` (0% missing allowed), `3h` (<=34% missing), `6h`, `24h`, `72h` (<=25% missing), and `api_7d` (`k=0.85`).
- **Forecast / History Separation:** `WeatherService` splits payloads at the current `Asia/Colombo` hour (`obs_dt > ref_hour` -> `is_forecast=True`) and filters `is_forecast=False` and `obs_dt <= current_hour` before calling `CausalFeatureEngineer`.
- **Failure & Missingness Handling:** API/network failures are logged per station and never converted to `0.0` rainfall. Empty or missing essential rainfall returns `Insufficient Data` in `FloodRiskEngine` and `LandslideRiskEngine`.

---

## 5. New API Endpoints
- `GET /api/v1/weather/summary` — Basin-level weather summary
- `GET /api/v1/weather/stations` — All 9 reference stations and availability
- `GET /api/v1/weather/stations/{station_id}` — Single station weather & engineered accumulations
- `GET /api/v1/weather/history/{station_id}` — Past/current model-estimated series
- `GET /api/v1/weather/forecast/{station_id}` — Future forecast series (separated)
- `GET /api/v1/weather/status` — Collection run status, freshness, age, and failures
- `POST /api/v1/weather/collect` — Admin-only manual trigger (`X-Admin-Key` matching `CG_ADMIN_API_KEY`)
- `POST /api/v1/assessments/flood/automatic`
- `POST /api/v1/assessments/landslide/automatic`
- `POST /api/v1/assessments/combined/automatic`

---

## 6. Test Results
- **Backend (`python -m pytest -q`):** All existing tests + new Day 15 tests in [`test_weather_integration.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_weather_integration.py) pass with mocked Open-Meteo responses.
- **Frontend:** `npm --prefix frontend run typecheck`, `npm --prefix frontend run lint`, and `npm --prefix frontend run build` all pass with 0 errors.
- **Live Open-Meteo Probe:** Executed in the local sandbox environment where outbound DNS/network is disabled (`[Errno 11001] getaddrinfo failed`); verified that all 9 station failures were logged cleanly (`status="failed"`) and automatic assessments returned `Insufficient Data` without fabricating rainfall. Live external collection must be verified in a network-enabled environment.

---

## 7. Remaining Limitations
- Open-Meteo values are NWP grid (~11 km) model estimates, not physical rain-gauge measurements.
- Local Copernicus DEM, SoilGrids, geology, land-cover, and historical disaster archives remain unavailable (`missing_features` preserved in assessments).
- SQLite `data/weather.db` on Render free tier is ephemeral until migrated to managed PostgreSQL.
- Live external Open-Meteo network collection could not complete inside the network-isolated sandbox and should be run in a network-connected runtime.
