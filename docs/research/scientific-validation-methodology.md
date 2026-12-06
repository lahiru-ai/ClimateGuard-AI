# ClimateGuard AI: Independent Scientific Validation Methodology

**Document Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Scope:** Independent validation protocols, leakage-prevention rules, and uncertainty taxonomy for Rainfall, Flood, and Landslide components in the Kalu Ganga Basin.

---

## 1. Independent Validation Methodologies

### 1.1 Rainfall Validation (CHIRPS v3.0 `rnl`/`sat` & Open-Meteo vs. Physical Gauges)
Compare gridded estimates (`0.05°` CHIRPS, `~9–11 km` Open-Meteo) against Department of Meteorology physical rain-gauge records (`08:30 SLST` 24h totals, **never** treating `rnl`/`sat` as independent ground truth):
- **Continuous Error Metrics:** `MAE` (mm/day), `RMSE` (mm/day), `Mean Bias` (`mean(estimate - gauge)`), and Pearson/Spearman correlation (`r`, `rho`).
- **Extreme-Event Contingency:** Hit Rate (POD), False Alarm Ratio (FAR), and Critical Success Index (CSI) at NBRO/flood-relevant daily thresholds (`>50`, `>75`, `>100`, `>150 mm/day`).
- **Temporal Alignment & Missingness:** Align CHIRPS UTC calendar days with `08:30 SLST` (`03:00 UTC`) gauge accumulation windows (testing `t` vs `t-1`/`t+1` shift sensitivity); exclude missing/trace-ambiguous days explicitly without zero-imputation.

### 1.2 Flood Model Validation (vs. Irrigation Gauges & Verified Flood Footprints)
Evaluate `FloodRiskEngine` against Department of Irrigation river stage/discharge (`Ratnapura`, `Ellagawa`, `Millakanda`, `Putupaula`) and independently documented flood events:
- **Metrics:** Event detection rate (recall), false-alarm rate, missed-event rate, event-based **precision and recall** (evaluated on deduplicated physical episodes, **not** raw DesInventar DataCard rows), and **lead time** (hours between `Elevated`/`High` signal and observed minor/major flood stage exceedance).
- **Spatial & Temporal Limitations:** Point-level assessments cannot validate 2D inundation extents; tidal/estuarine backwater at `Putupaula`/`Kalutara` and upstream-to-downstream routing lags must be evaluated separately by station.

### 1.3 Landslide Model Validation (vs. Verified NBRO Inventories)
Evaluate `LandslideRiskEngine` against NBRO GPS/polygon landslide inventories (separating rainfall-triggered natural failures from anthropogenic cut-slope failures):
- **Metrics:** Event-based **precision and recall**, detection rate, spatial agreement (ROC-AUC / PR-AUC across slope units or pixels, plus NBRO `1:10k`/`1:50k` zonation overlap), and temporal out-of-sample evaluation.
- **Class Imbalance & Location Uncertainty:** Account for severe non-event vs. event class imbalance using Precision–Recall curves alongside ROC; exclude or sensitivity-test records with GN-polygon-only or boundary-intersection uncertainty (`123` GNs) separately from GPS-verified points.

---

## 2. Leakage Prevention Protocol

1. **Strict Split Independence:** Partition data into disjoint **Training/Exploration**, **Calibration**, and **Holdout Test** sets.
2. **Temporal Separation:** Use strictly forward-in-time temporal splits (e.g., pre-2016 calibration vs. `2016–2019` + `2020–2026` holdout once post-2019 DMC/NBRO data are acquired) with zero future-to-past leakage (`assert_no_feature_leakage`).
3. **Event-Group Separation:** Group all DataCards sharing a physical storm episode (`(event_date, event_type)` / `serial` campaign) into the **same** split so multi-GN rows from one storm (`FL2008`) never appear in both calibration and test sets.
4. **Spatial Separation:** Evaluate spatial generalization via leave-one-subbasin-out or leave-one-DSD-out cross-validation, isolating boundary-crossing GNs.
5. **Duplicate Prevention:** Exclude or consolidate `duplicate_review_flag=True` pairs prior to splitting so identical impact records cannot cross splits.
6. **Provenance Isolation:** Never allow satellite-derived rainfall (`CHIRPS`, `IMERG`, `Open-Meteo`) or global ML soil maps (`SoilGrids`) to serve as ground-truth labels; ground-truth validation requires physical gauges, surveyed stages, and verified NBRO/Irrigation records.

---

## 3. Uncertainty & Evidence-Quality Taxonomy

ClimateGuard AI strictly separates **evidence quality** (confidence in inputs/model) from **prediction probability** (not available in the current uncalibrated prototype):

| Uncertainty Dimension | Definition & Current Prototype Source |
|---|---|
| **Observation Uncertainty** | Measurement/disaggregation error in NWP (`Open-Meteo`) or pentadal CHIRPS (`rnl` vs `sat`, `MAE = 5.50 mm/day`) vs. physical gauges. |
| **Spatial Uncertainty** | `~5.5–11 km` rainfall grids vs. `30 m` DEM; `99.43%` ungeocoded DesInventar; `123` divide-crossing GNs; unverified HydroSHEDS. |
| **Temporal Uncertainty** | `08:30 SLST` vs. UTC day boundaries; `data/weather.db` staleness (`2026-11-26`); missing `2020–2026` events; `86.19%` `2000s` reporting skew. |
| **Model Uncertainty** | Uncalibrated `ProvisionalFloodWeights` / `ProvisionalLandslideWeights`; omitted 2D hydraulics, pore-water pressure, and GSMB lithology. |
| **Missing-Data Uncertainty** | `api_7d=None` on arbitrary points; missing DEM outside Kalu Ganga (reduced-capability re-normalization); `35` failed SoilGrids WCS layers. |
| **Dataset Provenance & Quality** | 4-tier classification (`measured`, `remote_estimate`, `model_prediction`, `official_advisory`) + `UncertaintyReport` (`ELEVATED_UNCERTAINTY`). |
