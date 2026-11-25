# ClimateGuard AI — Day 5 Landslide Risk Assessment Engine Report

**Date**: 2026-11-25  
**Base Commit**: `72d5a0e`  
**Status**: Complete (60/60 tests passing; awaiting approval for Day 6)  

---

## 1. Architecture & Separate Indicators

Implemented in [backend/src/models/landslide_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/src/models/landslide_risk_engine.py), reusing `FeatureVector`, `HistoricalEventRecord`, `ProvenanceLabel`, `DataQualityValidator`, `ElevationService.validate_coordinates`, `IndicatorResult`, `EvidenceQuality`, `COLOMBO_TZ`, `KALU_GANGA_BBOX`, `NBRO_THRESHOLDS`, and `SYSTEM_DISCLAIMER_NOTICE` without coupling landslide calculations to flood assumptions.

### 6 Separate Indicators
1. **`rainfall_intensity`**: $\max(R_{1\text{h}}/75.0,\; R_{3\text{h}}/110.0)$ clamped to $[0, 1]$.
2. **`antecedent_rainfall_wetness`**: Mean of available normalized $(R_{24\text{h}}/150.0,\; R_{72\text{h}}/200.0,\; \text{API}_{7\text{d}}/200.0,\; \text{soil\_moisture\_pct}/100.0,\; \text{valid TWI}/15.0)$.
3. **`slope_and_terrain`**: `slope_degrees / 35.0` clamped to $[0, 1]$. Runs in reduced-capability mode (`available=False`, `score=None`) when real DEM slope is absent.
4. **`soil_and_geological_context`**: Evaluates `clay_content_pct`, `distance_to_fault_km`, and `geology_unit` only when `is_verified_soil_geology=True`.
5. **`land_cover_context`**: Susceptibility lookup (`bare_cut_slope`, `disturbed_urban_slope`, `cropland_tea_rubber`, `shrub_grassland`, `dense_forest`) only when `is_verified_land_cover=True`.
6. **`historical_landslide_evidence`**: Counts only `verified_official` landslide events with `event_date <= observation_time`. Returns `available=False`, `score=None` when 0 events match.

---

## 2. NBRO Reference Criteria & Provisional Assumptions

- **`NBROReferenceCheck`**: Evaluates `rain_1h_mm` and `rain_24h_mm` against NBRO reference guidelines (`>=75mm/24h` Level 1, `>=100mm/24h` Level 2, `>=150mm/24h` or `>=75mm/1h` Level 3) with `is_official_warning=False`, explicitly noting it is **not** an official NBRO warning and **not** a complete landslide probability model.
- **Provisional Weights (`ProvisionalLandslideWeights`)**: `0.25` intensity, `0.25` antecedent wetness, `0.25` slope/terrain, `0.10` soil/geology, `0.05` land cover, `0.10` historical evidence (normalized over available indicators).

---

## 3. Automated Test Results

Added 7 Day 5 tests in [test_landslide_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/tests/test_landslide_risk_engine.py):

- `python -m pytest backend/tests`: **60 passed in 0.47s**
- `python -m unittest discover -s backend/tests -v`: **Ran 60 tests in 0.114s — OK**

---

## 4. Known Limitations
1. SoilGrids 250m, GSMB 1:100k geological sheets, ESA WorldCover 10m, Copernicus DEM, and NBRO historical archives are not yet locally ingested, so soil/geology, land-cover, slope, and historical indicators run in reduced-capability mode unless verified inputs are supplied.
2. Provisional weights and normalization scales are uncalibrated research assumptions.
3. 30m DEM resolution smooths small (<15 m) steep road-cut failures common in Ratnapura.
