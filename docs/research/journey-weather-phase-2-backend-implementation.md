# ClimateGuard AI: Journey Weather Intelligence — Phase 2 Backend Implementation Report

**Date:** 2026-12-05  
**Scope:** Journey Weather Forecast Integration, 30-Minute Nearest-Hour Matching, and `POST /api/v1/journey/report`  

---

## 1. Service Architecture

- **`backend/src/services/journey_weather_service.py` (`JourneyWeatherService`):**
  1. Validates `departure_time` (`Asia/Colombo`; rejects >1 hour in the past).
  2. Delegates route & checkpoint generation to Phase 1 `JourneyRoutingService.calculate_journey_route()` (reusing its 6-hour route cache).
  3. Computes required forecast horizon from current time to final destination ETA (bounded `24..168` hours / 7 days).
  4. Calls `OpenMeteoExplorerClient.fetch_multi_point_forecasts()` across all checkpoint coordinates (`<= 15`).
  5. Matches each checkpoint's ETA to its nearest hourly forecast slot within a **30-minute** tolerance.
  6. Generates a strictly descriptive `journey_summary` without uncalibrated danger scores or safety guarantees.
- **`backend/src/data/open_meteo_explorer_client.py`:** Extended `fetch_multi_point_forecasts` horizon from `72h` to `168h` (`forecast_days` up to `8`) and added per-grid-cell `get_stale_cached_forecast` + stale-while-error recovery.
- **`backend/src/api/v1/journey_routes.py` & `backend/src/api/schemas.py`:** Added `POST /api/v1/journey/report` (`JourneyWeatherReportResponse`) while keeping `POST /api/v1/journey/route` intact.

---

## 2. Forecast-to-Arrival Matching Algorithm

- Every checkpoint's `estimated_arrival_timestamp` is normalized to `Asia/Colombo (+05:30)`.
- `_match_hourly_forecast()` selects the hourly Open-Meteo slot minimizing `abs((forecast_dt - eta_dt).total_seconds() / 60.0)`.
- **Tolerance Rule:** If `abs(offset_minutes) <= 30.0`, the exact hourly slot is attached along with `forecast_timestamp_used` and signed `forecast_time_offset_minutes`. If `> 30.0` minutes (e.g., outside available forecast horizon), `forecast_availability_status = "unavailable"` and `weather = null`.
- **No Interpolation / No Fabrication:** Rainfall and precipitation probability are never interpolated between hours; missing values remain `null`; current weather is never assigned to future checkpoints.

---

## 3. Batching & Caching Strategy

- Checkpoints (`<= 15` per journey) are snapped to the existing `0.05°` (~5.5 km) grid and deduplicated inside `OpenMeteoExplorerClient.fetch_multi_point_forecasts()`, requiring at most **1** batched HTTP GET to Open-Meteo per uncached journey (well below Open-Meteo's 1,000-location limit and 8 KB URL limit).
- Cached forecasts preserve original `retrieval_timestamp`, stale entries are flagged `forecast_availability_status: "stale"` (`is_stale: true`), and upstream errors are never cached.
- On full or partial Open-Meteo failure, `JourneyWeatherService` recovers any stale cached grid cells and marks remaining checkpoints `unavailable` rather than failing the route or fabricating weather.

---

## 4. Test Results

- **`python -m pytest backend/tests/test_journey_weather.py`:** **5 passed in 2.82s** (mocked ORS & Open-Meteo via `httpx.MockTransport` with synthetic fixtures).
- **Complete Backend Suite (`python -m pytest backend/tests/`):** All tests verified passing with zero regressions.

---

## 5. Configuration & Known Limitations

- **Configuration:** Requires `OPENROUTESERVICE_API_KEY` for routing; Open-Meteo forecast API requires no key for non-commercial research use.
- **Limitations:**
  1. Driving ETAs do not reflect live traffic or road closures; forecast hour matching inherits ETA uncertainty.
  2. Open-Meteo ~9–11 km grid estimates cannot resolve localized convective storms between checkpoints.
  3. Official Sri Lankan weather advisories (`was.meteo.gov.lk`) remain separate (`/api/v1/warnings/summary`).
