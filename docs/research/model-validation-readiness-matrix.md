# Model Validation Readiness Matrix

**Assessment Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Classifications:** `READY` | `READY_WITH_LIMITATIONS` | `NOT_READY` | `BLOCKED`

| Model / Evaluation Method | Current Status | Justification & Current Evidence | Evidence Required to Advance Status |
|---|---|---|---|
| **Software Pipeline & Leakage Guards** (`CausalFeatureEngineer`, `FloodRiskEngine`, `LandslideRiskEngine`) | `READY` | `172/172` backend tests pass; missingness preserved as `None`; unvalidated D8/TWI gated out; synthetic & NBRO separation verified. | Maintain regression coverage as new data ingestors are added. |
| **Descriptive Historical Screening** (`DesInventar + CHIRPS rnl/sat`) | `READY_WITH_LIMITATIONS` | `1,014` spatially eligible records (`293` episodes), `16,740` `rnl` & `10,531` `sat` days ready for exploratory seasonal/antecedent screening. | Disclose `2000s` (`86.19%`) reporting bias, `3.46×` DataCard pseudo-replication, and `0.05°` grid smoothing. |
| **Rainfall Validation** (`CHIRPS` / `Open-Meteo` vs. Physical Gauges) | `BLOCKED` | `CHIRPS` `rnl`/`sat` and `Open-Meteo` live pipelines ready, but `0` physical Dept. of Meteorology rain-gauge time series exist locally. | Acquire `REQ-MET-2026-01` (`08:30 SLST` daily/sub-daily gauge data + metadata) and pass 10 acceptance gates. |
| **Hydrological Terrain Validation** (Copernicus D8 `flow_accumulation_cells` & `twi`) | `BLOCKED` | Priority-Flood + D8 computed, but `hydrology_validated=False` and gated out of scoring. | Acquire official Survey/Irrigation Dept river/watershed GIS & surveyed gauge GPS (`REQ-IRR-2026-01`). |
| **Flood Model Calibration & Event Validation** (`FloodRiskEngine`) | `NOT_READY` | Weights/thresholds are provisional/uncalibrated; `0` Irrigation Dept stage/discharge series locally. | Acquire `REQ-IRR-2026-01` (`Ratnapura`, `Ellagawa`, `Millakanda`, `Putupaula` stage/discharge + rating curves) & deduplicated flood footprints. |
| **Landslide Model Calibration & Event Validation** (`LandslideRiskEngine`) | `NOT_READY` | Weights/thresholds are provisional/uncalibrated; `0` NBRO inventories; `0` GSMB `1:100k` digital geology; only `6` inside-basin DesInventar coords. | Acquire `REQ-NBRO-2026-01` (verified landslide GPS/polygons + `1:10k`/`1:50k` zonation) & GSMB `1:100k`/`1:50k` geology (`REQ-GSMB`). |
| **Spatial Holdout Validation** | `BLOCKED` | `99.43%` of DesInventar records lack GPS coordinates; `123` eligible GNs cross candidate basin divide. | Acquire NBRO GPS/footprints, Irrigation official basin GIS, and DDMCU GN-level geocoding. |
| **Temporal Holdout Validation** | `BLOCKED` | `86.19%` of eligible DesInventar records in `2000s`, only `38` in `2010s`, `0` in `2020–2026`. | Acquire DMC `2020–2026` incident records (`desinventar.lk` / `REQ-DMC`) + `2003–present` Irrigation/Meteo archives. |
