# Sri Lanka National Risk Map — Implementation Report

**Implementation Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Scope:** Expanded ClimateGuard AI's Risk Map to **Sri Lanka • National Flood & Landslide Research Prototype**, preserving Kalu Ganga as the first detailed local research area without fabricating national datasets or altering model weights/thresholds.

---

## 1. Files Inspected, Created & Modified

- **Created:**
  - [`geographic-coverage-registry.json`](file:///d:/ClimateGuard%20AI/data/manifests/geographic-coverage-registry.json) (`10` entries distinguishing `national`, `regional`, `kalu_ganga_only`, `partially_acquired`, and `unavailable`)
  - [`lka_admin2_simplified.geojson`](file:///d:/ClimateGuard%20AI/data/geo/boundaries/lka_admin2_simplified.geojson) (`25` Sri Lankan districts simplified via Douglas-Peucker `tol=0.0015°`, `237,531` bytes)
  - [`national_gis_service.py`](file:///d:/ClimateGuard%20AI/backend/src/gis/national_gis_service.py)
  - [`test_national_risk_map.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_national_risk_map.py)
  - [`national-risk-map-coverage-audit.md`](file:///d:/ClimateGuard%20AI/docs/research/national-risk-map-coverage-audit.md)
  - [`national-risk-map-implementation-report.md`](file:///d:/ClimateGuard%20AI/docs/research/national-risk-map-implementation-report.md)
- **Modified:**
  - [`routes.py`](file:///d:/ClimateGuard%20AI/backend/src/api/v1/routes.py) (added `/api/v1/gis/coverage-registry`, `/api/v1/gis/national-boundary`, `/api/v1/gis/districts`, `/api/v1/gis/basins`)
  - [`types.ts`](file:///d:/ClimateGuard%20AI/frontend/src/lib/types.ts), [`api-client.ts`](file:///d:/ClimateGuard%20AI/frontend/src/lib/api-client.ts), [`LeafletRiskMap.tsx`](file:///d:/ClimateGuard%20AI/frontend/src/components/LeafletRiskMap.tsx), [`page.tsx`](file:///d:/ClimateGuard%20AI/frontend/src/app/risk-map/page.tsx)

---

## 2. National vs. Kalu Ganga Coverage & Gaps

- **Nationally Available:** `ADM0` Sri Lanka boundary (`lka_admin0_simplified.geojson`), `ADM2` 25 Districts (`lka_admin2_simplified.geojson`), and live Open-Meteo NWP weather (`~9–11 km` on demand).
- **Regional (2/25 Districts):** DesInventar (`1974–2019`, Ratnapura & Kalutara only).
- **Kalu Ganga Only:** Copernicus DEM GLO-30 (`~30.8 m`), HydroSHEDS (`candidate_unverified`), CHIRPS v3.0 (`1981–2026-10`), ESA WorldCover 2021 (`10 m`), SoilGrids 250m (`94/129` WCS layers), and the `9` approximate reference points.
- **National Coverage Gaps:** National `30 m` DEM, national river-basin boundaries (outside Kalu Ganga candidate), physical Meteo rain gauges, Irrigation river gauges, NBRO landslide inventories/zonation, GSMB `1:100k` geology, and `2020–2026` DesInventar records remain unavailable locally.

---

## 3. Navigation, Filtering & Backend–Frontend Consistency

- **Default Viewport:** Whole island of Sri Lanka (`center=[7.87, 80.7]`, `zoom=7`, `bounds=[[5.85, 79.45], [9.9, 81.95]]`).
- **3-Level Navigation:**
  - **National View:** Sri Lanka (`ADM0`) + coverage registry summary.
  - **Regional View:** All `25` Districts (`/api/v1/gis/districts?district=...`, explicitly marked `administrative_boundary_not_watershed`) and River Basins (`/api/v1/gis/basins`, currently `kalu_ganga_candidate` only).
  - **Local Research View:** 9 approximate Kalu Ganga reference locations (`KG-RAT`..`KG-ELA`).
- **Persistent UI Disclaimer:** `"This platform is a research prototype. Geographic coverage, data availability and risk classifications vary by dataset and location. Model outputs are not official disaster warnings or confirmation of safety."`

---

## 4. Verification & Test Results

- **Backend Tests (`test_national_risk_map.py`, `test_baseline_evaluation.py`, `test_api_v1.py`):** **`20 passed in 2.81s`** (`0` failed, `0` skipped), confirming national boundary/viewport, 25 districts & backend filtering, coverage restrictions on non-Kalu Ganga districts, Kalu Ganga-only basin metadata, missing-data `Insufficient Data`, and unchanged baseline v1/v2 outputs.
- **Frontend:** `npm run typecheck` (`0` errors), `npm run lint` (`0` warnings/errors), and clean `npm run build` executed.
