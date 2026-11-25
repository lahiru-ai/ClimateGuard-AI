# ClimateGuard AI — Day 4 Flood Risk Assessment Engine Report

**Date**: 2026-11-25  
**Base Commit**: `d67040c`  
**Status**: Complete (53/53 tests passing; awaiting approval for Day 5)  

---

## 1. Architecture & Design

Implemented in [backend/src/models/flood_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/src/models/flood_risk_engine.py), reusing `FeatureVector` and `HistoricalEventRecord` from `feature_schema.py`, `DataQualityValidator` from `data_quality.py`, `ElevationService.validate_coordinates` from `elevation_service.py`, `COLOMBO_TZ`, and `KALU_GANGA_BBOX` / `SYSTEM_DISCLAIMER_NOTICE` from `config.py`.

### Separate Explainable Indicators
1. **`rainfall_intensity`**: $\max(R_{1\text{h}}/50.0,\; R_{3\text{h}}/90.0)$ clamped to $[0, 1]$.
2. **`accumulated_rainfall`**: Mean of available normalized ratios $(R_{24\text{h}}/150.0,\; R_{72\text{h}}/250.0,\; \text{API}_{7\text{d}}/200.0)$ clamped to $[0, 1]$.
3. **`terrain_drainage_context`**: Requires verified DEM `elevation_m` and `slope_degrees` (plus optional `is_verified_river_geometry` distance and `flow_accumulation_cells`). When unavailable, runs in **reduced-capability mode** (`available=False`, `score=None`) without inventing terrain values.
4. **`historical_flood_evidence`**: Counts only `verified_official` flood events with `event_date <= observation_time` (`min(1.0, 0.4 + 0.2 * count)`). When 0 events match, `available=False`, `score=None`—absence of records is never treated as zero flood risk.

---

## 2. Provisional Assumptions & Classification

- **Provisional Weights (`ProvisionalFloodWeights`)**: `rainfall_intensity=0.30`, `accumulated_rainfall=0.40`, `terrain_drainage_context=0.20`, `historical_flood_evidence=0.10` (normalized across available indicators only). Labelled `PROVISIONAL_RESEARCH_ASSUMPTION (Uncalibrated)`.
- **Internal Prototype Categories** (`is_official_warning=False` always):
  - `Insufficient Data`: Both rainfall indicators unavailable.
  - `Low` (`< 0.25`), `Moderate` (`0.25–0.50`), `Elevated` (`0.50–0.75`), `High` (`>= 0.75`).
- **Evidence Quality (`EvidenceQuality`)**: Distinct from flood probability; evaluates provenance, freshness (`fresh <= 3h`, `aging <= 6h`, `stale > 6h`), and spatial verification. `SYNTHETIC_TEST_DATA`, stale observations, and unverified GIS inputs are capped at `Low` (or `Moderate` for fresh NWP without verified terrain/river geometry). `High` requires fresh `observed` rainfall + verified DEM + verified river geometry.

---

## 3. Automated Test Results

Added 10 Day 4 tests in [test_flood_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/tests/test_flood_risk_engine.py).

- `python -m pytest backend/tests`: **53 passed in 0.30s**
- `python -m unittest discover -s backend/tests -v`: **Ran 53 tests in 0.080s — OK**

---

## 4. Known Limitations
1. Provisional weights and normalization reference scales are uncalibrated research assumptions, not fitted against Irrigation Department river-gauge hydrographs.
2. No 1D/2D hydraulic routing or inundation depth mapping is performed.
3. Until real Copernicus DEM and HydroSHEDS river networks are ingested, `terrain_drainage_context` operates in reduced-capability mode.
