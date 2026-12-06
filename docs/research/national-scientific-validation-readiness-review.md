# ClimateGuard AI: National Scientific Validation Readiness Review

**Review Date:** 2026-12-06  
**Manifest:** [`national-scientific-validation-readiness.json`](../../data/manifests/national-scientific-validation-readiness.json)  
**Overall Readiness Status:** `READY_FOR_DESCRIPTIVE_RESEARCH_ONLY_NOT_VALIDATED`  
**Predictive Skill Claimed:** **None (`0` models scientifically validated)**

---

## 1. Executive Summary

ClimateGuard AI has completed national acquisition, integrity auditing, and descriptive processing for Sri Lanka administrative boundaries (`ADM0–ADM4`), Copernicus GLO-30 DEM (`30 m` DSM, slope, aspect), ESA WorldCover 2021 v200 (`10 m`), CHIRPS v3.0 Daily Final (`RNL` `1981–2026` and `SAT` `1998–2026`), and partial SoilGrids (`32/150` layers), alongside a full sensitivity/integrity audit of national extreme rainfall and Kalu Ganga DesInventar records.

**Critical Finding:** While the national raster and climate archive is **ready for descriptive research** (and physical terrain/landcover/rainfall inputs are largely ready for **model development** once integrated), **zero components are ready for independent scientific validation** because:
1. All `5` institutional ground-truth requests (Irrigation, Meteorology, NBRO, GSMB, DMC) remain **`NOT_SUBMITTED`**.
2. Existing historical disaster records (`DesInventar`, `2,300` rows) cover only `2` of `25` districts (`Ratnapura` & `Kalutara`), end in `2019-12-31`, lack GPS coordinates (`99.43%` ungeocoded), and exhibit `86.19%` `2000s` reporting skew and `3.46×` DataCard pseudo-replication.
3. Flood and landslide engines still use provisional uncalibrated weights (`ProvisionalFloodWeights`, `ProvisionalLandslideWeights`), omit lithology/2D hydraulics, and have not yet integrated the new national DEM/WorldCover/CHIRPS layers.

---

## 2. National Dataset Readiness Matrix

*(Readiness categories are kept strictly separate: `Descriptive` = descriptive climatology/terrain statistics; `Model Dev` = feature engineering/calibration inputs; `Indep. Validation` = ground-truth labels/reference observations.)*

| Dataset | Coverage & Resolution | Provenance | Integrity / Spatial / Temporal QA | Scientific Validation | Known Limitations | Descriptive | Model Dev | Indep. Validation |
|---|---|---|---|---|---|---|---|---|
| **ADM0–ADM4 Boundaries** | National (`14,022` GNs), Vector | Survey Dept via HDX COD-AB | Passed / Passed (`65,995 km²` UTM44N) / N/A | Validated reference boundary | GN polygons (`~1–15 km²`) are not point coordinates | **Yes** | **Yes** | **No** |
| **Copernicus GLO-30 DEM** | National (`12` tiles, `~30 m`), `float32` DSM | ESA/Airbus (AWS + PC) | Passed (`12/12` SHA-256) / Passed / N/A | Not validated | DSM (includes canopy/buildings), not bare-earth DTM; flow acc. & TWI not generated | **Yes** | **Yes** | **No** |
| **ESA WorldCover 2021 v200** | National (`4` tiles, `~10 m`), `uint8` | ESA Consortium (AWS + PC) | Passed (`779.5M` px) / Passed (`66,051.7 km²`) / 2021 epoch | Not validated | Conflates natural forest with tea/rubber; single 2021 epoch | **Yes** | **Yes** | **No** |
| **ISRIC SoilGrids v2.0** | National (`~250 m`), `32/150` layers | ISRIC WCS | Partial (`32/150` layers) / `94.484%` land / N/A | Not validated | `118` layers missing (`silt, soc, bdod, phh2o`); global ML, not lab samples | **Yes** | **No** *(incomplete)* | **No** |
| **CHIRPS v3.0 RNL** | National (`0.05°`, `99.788%`), `1981–2026-10-31` | UCSB CHC (ERA5-disagg.) | Passed / Passed / Passed (`2026` partial) | Not validated vs gauges | Pentadal disaggregation (~5.5 km); smooths convective peaks | **Yes** | **Yes** | **No** |
| **CHIRPS v3.0 SAT** | National (`0.05°`, `99.788%`), `1998–2026-10-31` | UCSB CHC (IMERG-disagg.) | Passed / Passed / Passed (`2026` partial) | Not validated vs gauges | `1.61×–1.97×` more `>=50–100 mm/d` exceedances than RNL; not gauges | **Yes** | **Yes** | **No** |
| **HydroSHEDS Candidate** | National (`~500 m`), Vector | WWF / HydroSHEDS | Passed / Candidate only / N/A | Not validated | Coarse ~500 m SRTM product; not official Survey/Irrigation river GIS | **Yes** | **No** | **No** |
| **DesInventar Hydro Records** | `2` districts only (`2,300` rows), `1974–2019` | DesInventar / DMC archive | Passed (`682` groups) / Partial (`1,014` elig.) / Biased | **Not Ready** | Missing `2020–2026`; `99.43%` ungeocoded; `86.19%` `2000s` skew | **Yes** *(caveated)* | **No** | **No** |

---

## 3. Institution-by-Institution Acquisition Priority Register

All five institutional request packages exist as drafts in `docs/research/` and `docs/research/official-reference-data/`, and all currently have `submission_status = NOT_SUBMITTED`:

| Priority | Request ID | Institution | Exact Data Required | Unblocked Pathway(s) |
|---|---|---|---|---|
| **P0** | `REQ-IRR-2026-01` | **Department of Irrigation** | Surveyed station IDs & coordinates (`Ratnapura`, `Ellagawa`, `Millakanda`, `Putupaula` + national stations), gauge types & zero-gauge datums (`m MSL`), daily/sub-daily water-level (`m`) & discharge (`m³/s`) series, stage-discharge rating curves, official minor/major/critical flood thresholds & provenance, QC/missing codes, historical station relocations/changes. | Flood prediction |
| **P0** | `REQ-MET-2026-01` | **Department of Meteorology** | Official WMO/Meteo station IDs & physical coordinates/elevation, daily `08:30 SLST` rainfall (`mm/day`, `1981–present`), sub-daily/hourly rainfall where available, observation-time conventions, station metadata & relocation/instrument history, QC/trace/missing-data flags. | Rainfall estimation comparison; Flood & Landslide event prediction |
| **P0** | `REQ-NBRO-2026-01` | **NBRO (LRRMD)** | Verified landslide failure coordinates (`lat/lon`, CRS), event dates & times, landslide type & failure classification (natural vs cut-slope), inventory completeness & positional uncertainty, geotechnical/geology references, `1:10,000` & `1:50,000` hazard zonation GIS layers, antecedent rainfall threshold revision history. | Landslide susceptibility; Landslide event prediction |
| **P1** | `REQ-05` | **Disaster Management Centre (DMC)** | Structured CSV/Excel disaster event table (`2020–2026`), event dates, hazard classifications, DSD/GND identifiers & any GPS coordinates, historical archive coverage/gap metadata, and reconciliation of `507` ambiguous/unresolved `1974–2019` DesInventar rows. | Flood prediction; Landslide event prediction |
| **P2** | `REQ-04` | **GSMB** | Digital `1:100,000` & `1:50,000` lithology, geological formations, and structural fault GIS layers. | Landslide susceptibility |

---

## 4. Independent Scientific Validation Pathways

All pathways enforce **strict leakage prevention**: (a) zero training/calibration on holdout years or holdout basins; (b) grouping all storm-episode records (`serial` / multi-day episode) into the same split; (c) never using satellite/reanalysis estimates (`CHIRPS`, `Open-Meteo`, `SoilGrids`) as ground-truth labels.

### 4.1 Flood Prediction Validation
- **Required Observations:** Department of Irrigation river stage/discharge & official flood-stage thresholds (primary), supplemented by DMC `2020–2026` consolidated flood footprints.
- **Spatial & Temporal Matching:** Match upstream basin-averaged rainfall (`t-14..t`) and station DEM/hydrology to each Irrigation gauge (`Ratnapura`, `Ellagawa`, `Millakanda`, `Putupaula`), accounting for upstream-to-downstream routing lag and tidal backwater at `Putupaula`.
- **Holdout & Baselines:** Forward temporal holdout (e.g., `pre-2018` calibration vs `2018–2026` test) + leave-one-subbasin-out spatial holdout. Compare against persistence and simple 24h/72h antecedent rainfall-threshold baselines.
- **Metrics & Minimum Skill Gate:** Event-based Precision, Recall, CSI, False Alarm Ratio, Lead Time (hours before stage exceedance), and NSE/KGE (if stage/discharge modeled). Minimum gate: statistically significant improvement over rainfall-threshold baseline on out-of-sample `2018–2026` events across `>=3` independent stations.

### 4.2 Landslide Susceptibility Validation (Static Spatial)
- **Required Observations:** NBRO GPS-verified landslide inventory + NBRO `1:10k/1:50k` zonation + GSMB lithology.
- **Spatial & Temporal Matching:** Map exact failure points (`30 m` DEM pixel / slope unit) excluding GN-only polygons from pixel-level scoring; separate natural rainfall-triggered slides from anthropogenic cut-slope failures.
- **Holdout & Baselines:** Spatial block / leave-one-DSD-out cross-validation (no random pixel split due to spatial autocorrelation). Compare against slope-angle-only and NBRO zonation baselines.
- **Metrics & Minimum Skill Gate:** ROC-AUC, PR-AUC (under severe class imbalance), and top-decile capture rate. Minimum gate: spatial holdout PR-AUC and ROC-AUC exceeding slope-only baseline across multiple districts.

### 4.3 Landslide Event Prediction Validation (Dynamic Spatio-Temporal)
- **Required Observations:** Dated NBRO failure inventory + Department of Meteorology daily/sub-daily gauges (`08:30 SLST`) + DMC `2020–2026` consolidated episodes.
- **Spatial & Temporal Matching:** Match failure date `t` (`08:30 SLST` alignment) and nearest verified Meteo gauge (`+` CHIRPS `3/7/14-day` antecedent sums) to slope-unit susceptibility.
- **Holdout & Baselines:** Forward temporal holdout (`2020–2026` test) with storm-episode grouping + seasonally matched non-event background days. Baseline: NBRO operational antecedent rainfall thresholds (`75/100/150 mm` tiers).
- **Metrics & Minimum Skill Gate:** Event POD, FAR, CSI, PR-AUC, and Brier Skill Score (if calibrated). Minimum gate: out-of-sample CSI/PR-AUC improvement over static NBRO rainfall thresholds without seasonal confounding.

### 4.4 Rainfall Estimation Comparison (CHIRPS RNL/SAT & Open-Meteo vs. Gauges)
- **Required Observations:** Department of Meteorology `08:30 SLST` physical daily/sub-daily gauges (`1981–present`, QC-flagged, no zero-imputation).
- **Spatial & Temporal Matching:** Extract enclosing `0.05°` CHIRPS pixel (and bilinear neighbor sensitivity) at verified gauge coordinates; test UTC-day vs `08:30 SLST` (`t` vs `t-1`/`t+1`) window alignment.
- **Holdout & Baselines:** Stratified by monsoon season (`DJF`, `MAM`, `JJAS`, `ON`), elevation band, and agro-climatic zone (Wet/Intermediate/Dry), comparing RNL vs SAT vs Open-Meteo.
- **Metrics & Minimum Skill Gate:** Continuous `MAE`, `RMSE`, `Mean Bias`, `Pearson r`, `Spearman rho`, and categorical `POD/FAR/CSI` at `25, 50, 75, 100 mm/day` + `Rx3day/Rx7day`. Minimum gate: quantify seasonal/orographic bias across `>=20` national gauges before calibrating hazard models.

---

## 5. Single Most Important Next Action

> **Finalize and formally submit the three P0 institutional ground-truth data requests (`REQ-IRR-2026-01` Department of Irrigation, `REQ-MET-2026-01` Department of Meteorology, and `REQ-NBRO-2026-01` NBRO)** — by completing the applicant placeholders and dispatching the already-prepared draft letters — because **no independent scientific validation of any ClimateGuard AI flood, landslide, or rainfall component can begin until physical gauge and GPS-verified hazard observations are obtained.**
