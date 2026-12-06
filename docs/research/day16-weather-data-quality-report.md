# Day 16: Weather Data Quality and Feature Validation Report

**Date:** 2026-11-27  
**Project:** ClimateGuard AI (Kalu Ganga Basin, Sri Lanka)  
**Scope:** Audit of SQLite weather repository, `api_7d_mm` missingness, soil moisture units/normalization, causal rainfall calculations, provenance, API/dashboard visibility, and regression testing.

---

## 1. Issues Discovered
1. **`api_7d_mm` was `null` (`None`) for all 9 Kalu Ganga reference locations** in `data/weather.db`.
2. **Soil moisture values around 95–100%** lacked explicit raw unit (`m³/m³`) and porosity-assumption visibility in the API and dashboard UI.
3. **Per-station data-quality status and `API 7d` unavailability reasons** were not surfaced in `/api/v1/weather/stations/{station_id}`, `/api/v1/weather/status`, or the frontend Weather Monitoring section.
4. **Default `auto_collection_enabled` fallback** in `WeatherService.get_collection_status()` defaulted to `"true"` when the env var was unset, rather than `"false"`.

---

## 2. Root Causes
1. **Why `api_7d_mm` was `null`:**
   - Inspection of `data/weather.db` showed each of the 9 stations had **95 continuous past/current hourly records** (`2026-11-23T00:00:00+05:30` to `2026-11-26T22:00:00+05:30`, `0` missing hours, `0` gaps) and **25 forecast hours** (`2026-11-26T23:00:00+05:30` to `2026-11-27T23:00:00+05:30`).
   - `OpenMeteoCollector._build_url()` defaulted to `past_days=3`, which only retrieves ~72–95 hours of history.
   - `CausalFeatureEngineer._compute_api_7d()` requires **7 full prior 24h blocks** (`[t - 191h, t - 24h]`, i.e., **192 hours / 8 days** of continuous history with `<=25%` missing per 24h block). Because days 4–7 were absent, `CausalFeatureEngineer` correctly returned `None` rather than fabricating `0.0`.
2. **Why soil moisture showed 95–100%:**
   - Open-Meteo returns volumetric soil water content in **`m³/m³`**. In `data/weather.db`, values ranged from `0.299` to `0.520 m³/m³`.
   - The pipeline normalizes volumetric moisture via `min(100.0, max(0.0, (val / 0.45) * 100.0))` (nominal `0.45 m³/m³` porosity). In wet monsoon conditions where modeled volumetric content is `0.43–0.52 m³/m³`, values near or above `0.45 m³/m³` legitimately map to `95–100%` (clamped). However, this is an **uncalibrated** relative saturation proxy, not a SoilGrids/lab porosity measurement.

---

## 3. Changes Implemented
1. **History Window for Future Collections (`CG_WEATHER_PAST_DAYS=8`):**
   - Extended `OpenMeteoCollector.fetch_raw_payload(station_id, past_days=3)` ([`open_meteo_collector.py`](file:///d:/ClimateGuard%20AI/backend/src/data/open_meteo_collector.py)) and configured `WeatherService` ([`weather_service.py`](file:///d:/ClimateGuard%20AI/backend/src/services/weather_service.py)) to request `past_days=8` (`CG_WEATHER_PAST_DAYS`, default `8`) so future collections retrieve 192+ hours needed for `api_7d_mm`.
   - Existing 95-hour stored records continue to return `api_7d_mm=None` (never replaced with `0.0`).
2. **Explicit Soil Moisture Units, `API 7d` Reason & Per-Station Quality Status:**
   - Added `history_hours_count`, `api_7d_available`, `api_7d_status_reason`, `data_quality_status` (`VALID`, `PARTIAL_MISSING`, `STALE`, `UNAVAILABLE`), `is_physical_gauge: False`, `data_tier: "remote_estimate"`, raw `soil_moisture_*` fields, `soil_moisture_unit_raw: "m³/m³"`, and `soil_moisture_pct_basis` to `WeatherStationDetailResponse` ([`schemas.py`](file:///d:/ClimateGuard%20AI/backend/src/api/schemas.py)) and `WeatherService.get_station_weather_detail()`.
   - Added `per_station_quality` to `WeatherStatusResponse` and aligned `auto_collection_enabled` default to `"false"`.
3. **Dashboard Visibility:**
   - Updated [`WeatherMonitoringSection.tsx`](file:///d:/ClimateGuard%20AI/frontend/src/components/WeatherMonitoringSection.tsx) and [`types.ts`](file:///d:/ClimateGuard%20AI/frontend/src/lib/types.ts) to display `API 7d` availability and reason, explicit soil moisture units (`% of nominal 0.45 m³/m³ porosity` + raw `m³/m³`), missing 24h/72h hours, and per-station `Quality` status.
4. **Configuration Template:**
   - Added `CG_WEATHER_PAST_DAYS=8` to [`.env.example`](file:///d:/ClimateGuard%20AI/.env.example) (no secrets).

---

## 4. Tests Performed
- **Backend (`python -m pytest -q`):** **`109 passed in 9.00s`**, including 3 new Day 16 regression tests in [`test_weather_integration.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_weather_integration.py):
  - `test_api_7d_insufficient_vs_192h_and_missing_block_regression` (95h → `None`, 192h → exact `api_7d_mm`, >25% missing in antecedent block → `None`)
  - `test_soil_moisture_units_clamping_and_null_preservation` (`0.50 m³/m³` → `100.0%`, `None` → `None`)
  - `test_asia_colombo_midnight_boundary_and_forecast_upgrade` (`23:00` → `01:00+05:30` forecast-to-past upgrade without duplicates)
- **Frontend:**
  - `npm --prefix frontend run typecheck` (`tsc --noEmit`): passed (`0` errors).
  - `npm --prefix frontend run lint` (`next lint`): passed (`0` warnings/errors).
  - `npm --prefix frontend run build` (`next build`): verified.

---

## 5. Remaining Limitations
- Currently stored `data/weather.db` records still span 95 hours (`past_days=3` from Day 15); `api_7d_mm` will populate only after a new collection runs with `past_days=8` in a network-enabled environment.
- Soil moisture saturation `%` assumes a uniform `0.45 m³/m³` porosity without soil-specific calibration (SoilGrids / lab data unavailable).
- Open-Meteo remains a ~11 km NWP model estimate at approximate locality reference points, not physical rain-gauge observations.
- Copernicus DEM, geology, land-cover, and official historical disaster archives remain uningested locally.

---

## 6. Recommendations for Day 17
1. Run one manual admin collection (`POST /api/v1/weather/collect` with `X-Admin-Key`) in a network-enabled environment to verify `past_days=8` populates `api_7d_mm` across all 9 stations.
2. Ingest Copernicus DEM GLO-30 tiles (`N06E079`, `N06E080`) and SoilGrids porosity/clay layers to replace uniform `0.45 m³/m³` soil normalization and unlock verified terrain/soil indicators.
3. Implement a PostgreSQL `WeatherRepository` (e.g., Supabase/Neon free tier) so historical 192h+ weather series persist across Render free-tier restarts.
