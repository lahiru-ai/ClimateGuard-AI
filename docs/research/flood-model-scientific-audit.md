# Flood Risk Engine — Scientific Audit Report

**Audit Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Audited Implementation:** [`flood_risk_engine.py`](file:///d:/ClimateGuard%20AI/backend/src/models/flood_risk_engine.py), [`uncertainty.py`](file:///d:/ClimateGuard%20AI/backend/src/models/uncertainty.py), [`risk_map_service.py`](file:///d:/ClimateGuard%20AI/backend/src/services/risk_map_service.py)  
**Scope:** Strictly read-only scientific audit; zero weights, thresholds, or code modified.

---

## 1. Input Variables & Provenance

| Input Variable | Live Risk Map Source | Station Automatic Source | Missing-Data Behaviour |
|---|---|---|---|
| `rain_1h_mm`, `rain_3h_mm`, `rain_24h_mm`, `rain_72h_mm` | Open-Meteo NWP (`remote_estimate`, `~9–11 km`) | `data/weather.db` (`2026-11-26`, stale) | Preserved as `None`; never coerced to `0.0` |
| `api_7d_mm` (`k=0.85`, `d=1..7`) | `None` (unavailable for arbitrary points) | `None` if `<192h` continuous history | Excluded from `accumulated_rainfall` mean if `None` |
| `elevation_m`, `slope_degrees` | Copernicus DEM GLO-30 (`~30.8 m`, Kalu Ganga AOI only) | Same | `None` outside AOI -> `terrain_drainage_context` unavailable |
| `distance_to_river_km` | HydroSHEDS HydroRIVERS v1.0 (`~500 m`, `candidate_unverified`) | Same | **Excluded** when `is_verified_river_geometry=False` |
| `flow_accumulation_cells` | Copernicus DEM Priority-Flood + D8 | Same | **Excluded** when `is_hydrology_validated=False` |
| `historical_events` | Not wired into live scoring (`None`) | `None` | Indicator `available=False`; absence != zero risk |

---

## 2. Weighting System, Normalization & Category Thresholds

All parameters in `ProvisionalFloodWeights` carry `assumption_label = "PROVISIONAL_RESEARCH_ASSUMPTION (Uncalibrated)"`:
- **Weights (`sum = 1.00`):** `rainfall_intensity` (`0.30`), `accumulated_rainfall` (`0.40`), `terrain_drainage_context` (`0.20`), `historical_flood_evidence` (`0.10`).
- **Indicator Formulas:**
  1. `rainfall_intensity`: `clamp01(max(rain_1h / 50.0, rain_3h / 90.0))`
  2. `accumulated_rainfall`: mean of available `min(1.0, rain_24h / 150.0)`, `min(1.0, rain_72h / 250.0)`, `min(1.0, api_7d / 200.0)`
  3. `terrain_drainage_context` (requires `elevation_m` AND `slope_degrees`): mean of `clamp01(1 - elev/100.0)` and `clamp01(1 - slope/20.0)` (plus `distance_to_river_km` only if `is_verified_river_geometry=True`, and `log10(fa+1)/4` only if `is_hydrology_validated=True`)
  4. `historical_flood_evidence`: `clamp01(0.4 + 0.2 * verified_prior_count)` (currently `available=False`)
- **Missing-Data Re-Normalization:** `composite = sum(w_i * s_i) / sum(w_i)` over available indicators. Outside Kalu Ganga AOI (or when DEM is missing), weights re-normalize strictly across `rainfall_intensity` (`0.30/0.70 = 42.9%`) and `accumulated_rainfall` (`0.40/0.70 = 57.1%`) — flagged as `reduced_capability_due_to_missing_terrain=True`. If both rainfall indicators are unavailable -> `Insufficient Data` (`composite = None`).
- **Category Cutoffs:** `< 0.25` `Low`, `< 0.50` `Moderate`, `< 0.75` `Elevated`, `>= 0.75` `High` (**provisional**, not flood probabilities, `is_official_warning=False`).

---

## 3. Empirical Evidence vs. Provisional Assumptions

| Component | Empirical Evidence? | Status |
|---|---|---|
| **Causal zero-leakage feature rules & missingness preservation** | Verified by software unit/integration tests | `SOFTWARE_VERIFIED` |
| **Copernicus DEM GLO-30 elevation & slope (inside AOI)** | `SOURCE_VERIFIED` raster (`~30.8 m`, Horn 1981) | `VERIFIED_INPUT_PROXY` |
| **Gating out unvalidated D8 `flow_accumulation_cells` & `distance_to_river_km`** | Verified via `scientific-integrity-remediation.md` | `VERIFIED_SAFEGUARD` |
| **Indicator weights (`0.30/0.40/0.20/0.10`), reference scales (`50/90/150/250/200 mm`), & cutoffs (`0.25/0.50/0.75`)** | **Zero empirical calibration** against Irrigation Dept stage/discharge | **`PROVISIONAL_UNCALIBRATED`** |
| **Terrain proxy (`elev/100`, `slope/20`) as flood inundation surrogate** | Heuristic only; does not model 2D floodplain hydraulics or upstream routing | **`PROVISIONAL_UNCALIBRATED`** |

---

## 4. Uncertainty Calculation & Scientific Limitations

1. **Uncertainty Separation (`UncertaintyReporter`):** Explicitly separates `evidence_quality` (`Insufficient`/`Low`/`Moderate`/`High`), `model_uncertainty_level` (`MODERATE`/`ELEVATED`/`HIGH_UNCERTAINTY`), `prediction_probability_status` (`NOT_AVAILABLE`), and `operational_warning_status` (`is_official_warning=False`).
2. **Core Scientific Limitations:**
   - **No Hydrometric Calibration:** Zero Irrigation Department river stage/discharge time series (`Ratnapura`, `Ellagawa`, `Millakanda`, `Putupaula`) exist locally.
   - **No Upstream-to-Downstream Routing:** Point-based evaluation ignores upstream catchment runoff accumulation and backwater/tidal effects at `Putupaula`/`Kalutara`.
   - **Clipped DEM Scope:** Outside `79.90°E–80.70°E, 6.40°N–6.95°N`, terrain is `None` and assessments run in rainfall-only reduced-capability mode.
   - **No Gauge Bias Correction:** Live inputs use `~9–11 km` Open-Meteo NWP estimates rather than physical `08:30 SLST` rain gauges.
