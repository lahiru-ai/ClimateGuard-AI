# Reproducible Baseline Evaluation Report

**Evaluation Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Deterministic Reference Timestamp:** `2026-11-26T22:30:00+05:30` (`data/weather.db` snapshot)  
**Evaluation Script:** [`baseline_evaluation.py`](file:///d:/ClimateGuard%20AI/backend/src/models/baseline_evaluation.py)  
**Machine-Readable Manifest:** [`baseline_evaluation_manifest.json`](file:///d:/ClimateGuard%20AI/data/processed/evaluation/baseline_evaluation_manifest.json)  
**QA Suite:** [`test_baseline_evaluation.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_baseline_evaluation.py) (`4/4 passed in 0.20s`)

---

## 1. Executive Summary

This reproducible baseline evaluation documents the exact deterministic behaviour of `FloodRiskEngine` and `LandslideRiskEngine` across all **9** Kalu Ganga reference locations (`data/weather.db` + Copernicus DEM GLO-30) and two boundary edge cases (missing terrain / missing rainfall) without altering any weights, thresholds, or engine logic.

**What These Results Mean:**
- Software determinism, missing-value preservation (`api_7d=None`, missing rainfall -> `Insufficient Data`), unvalidated D8/TWI gating (`excluded_unvalidated_indicators`), reduced-capability re-normalization, and uncertainty reporting (`ELEVATED_UNCERTAINTY`, `is_official_warning=False`) all function reproducibly.

**What These Results Cannot Establish:**
- **Predictive accuracy, calibration, or operational skill.** Because zero local physical rain-gauge, river-stage, or NBRO landslide ground-truth archives exist, no precision, recall, ROC-AUC, or probability calibration metrics can be computed. Software tests establish **code integrity**, not **scientific validity**.

---

## 2. Model Configuration Snapshot (Unmodified)

- **Flood (`ProvisionalFloodWeights`, Uncalibrated):** `rainfall_intensity=0.30`, `accumulated_rainfall=0.40`, `terrain_drainage_context=0.20`, `historical_flood_evidence=0.10`; scales `50/90/150/250/200 mm`; cutoffs `<0.25 Low`, `<0.50 Moderate`, `<0.75 Elevated`, `>=0.75 High`.
- **Landslide (`ProvisionalLandslideWeights`, Uncalibrated):** `rainfall_intensity=0.25`, `antecedent_rainfall_wetness=0.25`, `slope_and_terrain=0.25`, `soil_and_geological_context=0.10`, `land_cover_context=0.05`, `historical_landslide_evidence=0.10`; scales `75/110/150/200/200 mm`, `slope_critical=35.0°`; cutoffs `<0.25 Low`, `<0.50 Moderate`, `<0.75 Elevated`, `>=0.75 High`.

---

## 3. Deterministic Station Baseline Results (`2026-11-26` Snapshot)

| Station | Flood Category (`Index`) | Landslide Category (`Index`) | `api_7d_mm` | Excluded Unvalidated Indicators | Evidence Quality / Uncertainty | `is_official_warning` |
|---|---|---|---|---|---|---|
| `KG-RAT` | `Low (0.1613)` | `Moderate (0.2992)` | `None` | `flow_accumulation_cells`, `twi` | `Moderate` / `ELEVATED_UNCERTAINTY` | `False` |
| `KG-ELL` | `Low (0.1409)` | `Moderate (0.2909)` | `None` | `flow_accumulation_cells`, `twi` | `Moderate` / `ELEVATED_UNCERTAINTY` | `False` |
| `KG-PUT` | `Moderate (0.2787)` | `Low (0.1875)` | `None` | `flow_accumulation_cells`, `twi` | `Moderate` / `ELEVATED_UNCERTAINTY` | `False` |
| `KG-MIL` | `Low (0.0654)` | `Moderate (0.3740)` | `None` | `flow_accumulation_cells`, `twi` | `Moderate` / `ELEVATED_UNCERTAINTY` | `False` |
| `KG-MAG` | `Low (0.1626)` | `Moderate (0.3294)` | `None` | `flow_accumulation_cells`, `twi` | `Moderate` / `ELEVATED_UNCERTAINTY` | `False` |
| `KG-KAL` | `Moderate (0.2747)` | `Low (0.1781)` | `None` | `flow_accumulation_cells`, `twi` | `Moderate` / `ELEVATED_UNCERTAINTY` | `False` |
| `KG-PEL` | `Low (0.1363)` | `Low (0.2288)` | `None` | `flow_accumulation_cells`, `twi` | `Moderate` / `ELEVATED_UNCERTAINTY` | `False` |
| `KG-KUR` | `Low (0.1896)` | `Low (0.2141)` | `None` | `flow_accumulation_cells`, `twi` | `Moderate` / `ELEVATED_UNCERTAINTY` | `False` |
| `KG-ELA` | `Low (0.1087)` | `Moderate (0.2827)` | `None` | `flow_accumulation_cells`, `twi` | `Moderate` / `ELEVATED_UNCERTAINTY` | `False` |

### Edge-Case Verification
- **Missing Terrain (Outside Kalu Ganga AOI, `5/12/30/60 mm`):** Flood `Low (0.1828)` (`Moderate` evidence quality, rainfall-only re-normalized `0.30/0.70` + `0.40/0.70`), Landslide `Low (0.1795)` (`Moderate` evidence quality).
- **Missing Rainfall (Inside AOI, DEM present):** Flood `Insufficient Data (None)`, Landslide `Insufficient Data (None)`.

---

## 4. Engine Limitations & Validation Readiness

- **Active vs. Inactive Indicators:** Flood uses `2/4` (`rainfall_intensity`, `accumulated_rainfall`) + partial `terrain_drainage_context` (`elevation_m`, `slope_degrees` only); `historical_flood_evidence` is inactive. Landslide uses `3/6` (`rainfall_intensity`, `antecedent_rainfall_wetness`, `slope_and_terrain`); `soil_and_geological_context`, `land_cover_context`, and `historical_landslide_evidence` are inactive.
- **Independent Validation Readiness:** **`NOT_READY`** until institutional ground-truth requests (`REQ-IRR-2026-01`, `REQ-MET-2026-01`, `REQ-NBRO-2026-01`, `DMC 2020–2026`, `GSMB 1:100k`) are fulfilled and pass acceptance gates.
