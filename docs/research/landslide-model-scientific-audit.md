# Landslide Risk Engine — Scientific Audit Report

**Audit Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Audited Implementation:** [`landslide_risk_engine.py`](file:///d:/ClimateGuard%20AI/backend/src/models/landslide_risk_engine.py), [`uncertainty.py`](file:///d:/ClimateGuard%20AI/backend/src/models/uncertainty.py), [`risk_map_service.py`](file:///d:/ClimateGuard%20AI/backend/src/services/risk_map_service.py)  
**Scope:** Strictly read-only scientific audit; zero weights, thresholds, or code modified.

---

## 1. Input Variables & Active Availability

| Indicator (Weight) | Input Variables | Live Availability | Provisional Formula & Reference Scale |
|---|---|---|---|
| `rainfall_intensity` (`0.25`) | `rain_1h_mm`, `rain_3h_mm` | Open-Meteo NWP (`remote_estimate`) | `clamp01(max(rain_1h/75.0, rain_3h/110.0))` |
| `antecedent_rainfall_wetness` (`0.25`) | `rain_24h_mm`, `rain_72h_mm`, `api_7d_mm`, `soil_moisture_pct`, `twi` | `rain_24h`, `rain_72h`, `soil_moisture_pct` active; `api_7d=None` for arbitrary points; **`twi` excluded (`is_hydrology_validated=False`)** | Mean of `min(1, 24h/150)`, `min(1, 72h/200)`, `min(1, api_7d/200)`, `soil_moisture_pct/100` |
| `slope_and_terrain` (`0.25`) | `slope_degrees`, `elevation_m`, `aspect_degrees` | Copernicus DEM GLO-30 (inside Kalu Ganga AOI only; `None` outside) | `clamp01(slope_degrees / 35.0)` |
| `soil_and_geological_context` (`0.10`) | `clay_content_pct`, `depth_to_bedrock_cm`, `geology_unit`, `distance_to_fault_km` | **Unavailable (`is_verified_soil_geology=False`)** | `None` (GSMB `1:100k` missing; GLiM `0.5°` unsuitable; SoilGrids not wired into live engine) |
| `land_cover_context` (`0.05`) | `land_cover_class` | **Unavailable (`is_verified_land_cover=False`)** | `None` (WorldCover 2021 not wired into live point engine) |
| `historical_landslide_evidence` (`0.10`) | `historical_events` | **Unavailable (`None`)** | `None` (no verified NBRO inventory; DesInventar `99.43%` ungeocoded) |

---

## 2. Weighting, Missing-Data Behaviour & Threshold Provenance

- **Re-Normalization in Live Operation:** Because `soil_and_geological_context`, `land_cover_context`, and `historical_landslide_evidence` are `available=False`, active weights inside Kalu Ganga AOI re-normalize across `rainfall_intensity` (`0.25/0.75 = 33.3%`), `antecedent_rainfall_wetness` (`0.25/0.75 = 33.3%`), and `slope_and_terrain` (`0.25/0.75 = 33.3%`). Outside Kalu Ganga AOI (`slope=None`), weights re-normalize solely across `rainfall_intensity` (`50%`) and `antecedent_rainfall_wetness` (`50%`). If both rainfall indicators are missing -> `Insufficient Data`.
- **Category Cutoffs:** `< 0.25` `Low`, `< 0.50` `Moderate`, `< 0.75` `Elevated`, `>= 0.75` `High` (**provisional research index**, NOT landslide probability).
- **Threshold Provenance Separation:**
  - `ProvisionalLandslideWeights` (`intensity_1h_ref_mm=75.0`, `accum_24h_ref_mm=150.0`, `slope_critical_deg=35.0`, etc.) are **provisional uncalibrated research assumptions**.
  - `NBROReferenceCheck` evaluates `rain_1h` and `rain_24h` against public NBRO DSD-level guidelines (`>75 mm/24h` Level 1, `>100 mm/24h` Level 2, `>150 mm/24h` or `>75 mm/1h` Level 3, `https://www.nbro.gov.lk/`). It is strictly informational (`is_official_warning=False`) and overridden to `NOT_APPLICABLE_SYNTHETIC` in synthetic test mode.

---

## 3. Soil Moisture, Terrain & Geotechnical Limitations

1. **Soil Moisture Saturation Cap:** Open-Meteo `0–1 cm` volumetric soil moisture is normalized against a uniform nominal porosity (`0.45 m³/m³`), capping at `100.0%` for any `>= 0.45 m³/m³`. This is uncalibrated for Sri Lankan lateritic/saprolitic soils and does not measure deep pore-water pressure.
2. **Missing Lithology & Structural Controls:** GSMB `1:100,000` geology, faults, and saprolite thickness are absent; `twi` remains gated out until D8 routing is validated.
3. **No Empirical Slope-Stability Validation:** Zero NBRO historical landslide GPS/polygon inventories exist locally to calibrate `slope_critical_deg=35.0` or validate ROC/PR skill.
