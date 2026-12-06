# National Risk Map — Visual and Geographic Acceptance Audit

**Audit Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Target:** `http://127.0.0.1:3000/risk-map` & `http://127.0.0.1:8000/api/v1/*`  
**Machine-Readable Results:** [`national-risk-map-acceptance-results.json`](file:///d:/ClimateGuard%20AI/data/manifests/national-risk-map-acceptance-results.json)  
**Desktop & Mobile Browser Evidence:** `C:/Users/lahir/.gemini/antigravity/brain/7c4bea63-baa6-4e52-9e30-d19bf70cade1/browser_evidence/53bc4f3d-e232-44ba-895b-437d6e8885ce/final_step_32.png`

---

## 1. Executive Summary: `PASSED_WITH_MINOR_NON_BLOCKING_OBSERVATIONS`

All **7/7** live UI acceptance checks (Desktop `1440×900` and Mobile `390×844`) and all geographic/backend consistency checks **PASSED** after resolving two initial discrepancies discovered during the first audit pass.

---

## 2. Discrepancies Discovered & Corrected During Audit

1. **Stale Port-3000 Process (Resolved):** The initial browser pass hit a pre-existing `node` process on port `3000` serving the prior Kalu Ganga-only build. Stopping the stale process and starting a fresh `npm run start` production server resolved this.
2. **Mobile `390×844` Horizontal Grid Overflow (Resolved):** The `Temporal Assessment Log & Comparison` table inside `lg:grid-cols-3` caused the grid column to expand to `585 px` on mobile. Adding `min-w-0` to both grid columns in [`page.tsx`](file:///d:/ClimateGuard%20AI/frontend/src/app/risk-map/page.tsx) and rebuilding `.next` eliminated all horizontal overflow (`0` overflowing/clipped controls).

---

## 3. Geographic Correctness & Backend Consistency (Passed)

| Check | Observed Result | Status |
|---|---|---|
| **National Viewport Encloses Complete Island** | `adm0_bbox = [79.52187, 5.91875, 81.87903, 9.83562]` inside `[[5.85, 79.45], [9.9, 81.95]]` | **PASS** |
| **All 25 Districts Match Raw ADM2 & Render Inside Viewport** | `25/25` districts match `lka_admin2.geojson`, `EPSG:4326` | **PASS** |
| **Kalu Ganga Datasets Restricted to Actual Coverage** | All `23` non-Kalu-Ganga districts report `has_local_dem_coverage=False`, `has_local_chirps_coverage=False`, `has_local_desinventar_coverage=False` | **PASS** |
| **Backend Geographic Filtering Enforced** | `/api/v1/gis/districts?district=Kandy` -> `200`; `Atlantis` -> `404`; `/api/v1/gis/basins?basin_id=mahaweli` -> `404` | **PASS** |
| **Outside-Sri-Lanka Ocean Coordinate Rejection** | `(5.0, 78.0)` -> `422` (`Coordinates lie outside Sri Lanka land territory`) | **PASS** |
| **Outside-Kalu-Ganga Reduced Capability** | Kandy (`7.2906, 80.6336`) -> `regional_exploratory_outside_kalu_ganga`, `dem_available=False`, `reduced_capability_due_to_missing_terrain=True`, `is_official_warning=False` | **PASS** |

---

## 4. Live UI & Data Presentation Checks (Passed)

- **Title & Subtitle:** `Risk Map` / `Sri Lanka • National Flood & Landslide Research Prototype` verified.
- **Persistent Disclaimer:** Exact required text visible on both Desktop (`1440×900`) and Mobile (`390×844`).
- **3-Level Geographic Navigation:** Verified `National: Sri Lanka`, `Districts` (`Kandy`), `Basin: Kalu Ganga (Candidate)`, and `Local Research View` (`KG-RAT`), plus `Districts (ADM2)` and `Kalu Ganga AOI` layer toggles (`444` -> `419` -> `418` -> `444` SVG paths).
- **Console & Network:** `0` console errors and `0` HTTP `4xx`/`5xx` API errors.

---

## 5. Minor Non-Blocking Visual Observations (Recommended Future Polish)

1. **Global AppShell Top Header:** [`AppShell.tsx`](file:///d:/ClimateGuard%20AI/frontend/src/components/AppShell.tsx) still renders `Kalu Ganga Basin (Ratnapura & Kalutara) • Research Prototype` in the global top bar above the `/risk-map` page card.
2. **ADM0 Simplification Chord Artifact:** Pre-existing [`lka_admin0_simplified.geojson`](file:///d:/ClimateGuard%20AI/data/geo/boundaries/lka_admin0_simplified.geojson) renders one straight diagonal chord line across western Sri Lanka toward Jaffna due to Douglas-Peucker ring simplification.
