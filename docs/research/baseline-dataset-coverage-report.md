# Baseline Dataset Coverage Report

**Report Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Source Manifest:** [`baseline_evaluation_manifest.json`](file:///d:/ClimateGuard%20AI/data/processed/evaluation/baseline_evaluation_manifest.json)

---

## 1. Acquired Local Datasets (Non-Ground-Truth Estimates, Derived, & Historical Records)

| Dataset | Classification | Ground Truth? | Verified Local Coverage | Key Limitations |
|---|---|---|---|---|
| **CHIRPS v3.0 `rnl`** | Satellite + ERA5 Disaggregation Estimate | **No** | `1981-01-01` to `2026-10-31` (`16,740` days, `100.0%`, `0.05°`) | Pentadal disaggregation; `Nov 2026+` not yet released |
| **CHIRPS v3.0 `sat`** | Satellite + IMERG-Late Disaggregation Estimate | **No** | `1998-01-01` to `2026-10-31` (`10,531` days, `100.0%` of `sat` span) | `1981–1997` unavailable upstream; differs from `rnl` (`MAE=5.50 mm/d`) |
| **Open-Meteo NWP** | Model-Estimated Forecast / Analysis | **No** | Live `72h` past + `24h` forecast (`~9–11 km`); `weather.db` ends `2026-11-26` | Not physical gauges; `weather.db` stale (`auto_collection_enabled=false`) |
| **DesInventar (`lka`)** | Historical Administrative Event Records | **No** | `1974-10-01` to `2019-12-31` (`2,300` rows; `1,014` eligible / `293` episodes) | `99.43%` missing coords (`6` inside-basin pts); `86.19%` in `2000s`; `2020–2026` missing |
| **Copernicus DEM GLO-30** | Satellite Radar DSM | **No** | Kalu Ganga AOI (`2880×1980`, `~30.8 m`, `EPSG:4326`) | Clipped to AOI; D8 `flow_accumulation_cells` & `twi` unvalidated |
| **HydroSHEDS Candidates** | Derived Candidate Model Data | **No** | `403` HydroRIVERS + `9` HydroBASINS L08 (`MAIN_BAS=4080049010`) | `~500 m` candidate geometry; not official Survey/Irrigation boundary |
| **ESA WorldCover 2021** | Satellite-Derived Land Cover | **No** | Kalu Ganga AOI (`6600×9600`, `10 m`, `0` NoData) | 2021 static snapshot; conflates rainforest and agroforestry |
| **ISRIC SoilGrids 250m** | Global ML-Predicted Soil Properties | **No** | `94/129` WCS layers (`244×356`, `0–100 cm`) | `35` failed upstream WCS reads; not geotechnical boreholes |

---

## 2. Missing Official Ground-Truth Datasets (`available_locally = False`)

1. **Department of Irrigation (`REQ-IRR-2026-01`):** River stage, discharge, rating curves, gauge datums, and official Kalu Ganga watershed/river GIS.
2. **Department of Meteorology (`REQ-MET-2026-01`):** Physical `08:30 SLST` daily and sub-daily rain-gauge observations.
3. **NBRO — LRRMD (`REQ-NBRO-2026-01`):** Verified historical landslide GPS/polygon inventories and `1:10k`/`1:50k` hazard zonation GIS.
4. **DMC (`2020–2026`):** Structured post-2019 disaster incident tables (`desinventar.lk` HTTP 500).
5. **GSMB:** `1:100,000` provisional geology sheets and `1:50,000` Kalutara Sheet 73 GIS (`GLiM 0.5°` unsuitable).
