# ClimateGuard AI — Day 9 Interactive GIS Leaflet Dashboard Report

**Date**: 2026-11-25  
**Base Commit**: `8958767`  
**Status**: Complete (74/74 backend tests + `tsc` + `eslint` + `next build` passed; awaiting approval for Day 10)  

---

## 1. Map Architecture & Data Sources

- **Backend Endpoint**: Added `GET /api/v1/gis/study-area` ([routes.py](file:///d:/ClimateGuard%20AI/backend/src/api/v1/routes.py), [assessment_service.py](file:///d:/ClimateGuard%20AI/backend/src/services/assessment_service.py)) serving `data/geo/kalu_ganga_basin.geojson` along with its `StudyAreaValidator` report (`is_verified_watershed: false`).
- **Frontend Map Component**: [LeafletRiskMap.tsx](file:///d:/ClimateGuard%20AI/frontend/src/components/LeafletRiskMap.tsx) loaded via `next/dynamic(..., { ssr: false })` inside [risk-map/page.tsx](file:///d:/ClimateGuard%20AI/frontend/src/app/risk-map/page.tsx).
- **Basemap**: OpenStreetMap tiles (`https://tile.openstreetmap.org/{z}/{x}/{y}.png`) with visible `© OpenStreetMap contributors` attribution.
- **Controls**: Zoom in/out, drag/pan, Fullscreen toggle, **Zoom to Study Area**, and click-on-map coordinate selection.

---

## 2. Available vs. Unavailable Layers

| Layer | Status | Details |
|---|---|---|
| **Base Map (OpenStreetMap)** | **Available** | Standard OSM tiles with attribution. |
| **Approximate Study Area (AOI)** | **Available (Unverified)** | Rendered with a dashed sky-blue outline (`is_verified_watershed=false`). |
| **Reference Points (4 Markers)** | **Available (Unverified)** | Explicitly labelled *"Unverified Reference Point (Approximate Locality)"*. |
| **Selected Point Assessment** | **Available (Point Only)** | Single point marker evaluated via `/assessments/flood` or `/assessments/landslide`; never expanded into a fake risk polygon. |
| **River Network** | **Unavailable (Disabled)** | Verified HydroSHEDS / Survey Dept river geometry not yet ingested. |
| **Elevation (DEM) & Slope** | **Unavailable (Disabled)** | Copernicus DEM GLO-30 tiles (`N06E079`, `N06E080`) not yet downloaded. |
| **Flood / Landslide Risk Zones** | **Unavailable (Disabled)** | No basin-wide inundation or susceptibility maps are fabricated. |

---

## 3. Automated Test & Build Results

- **Backend (`python -m pytest backend/tests`)**: **74 passed in 2.12s** (includes new `test_gis_study_area_endpoint_preserves_unverified_flag`).
- **TypeScript (`npm --prefix frontend run typecheck`)**: `tsc --noEmit` exited `0` (0 errors).
- **ESLint (`npm --prefix frontend run lint`)**: `✔ No ESLint warnings or errors`.
- **Production Build (`npm --prefix frontend run build`)**:
  ```text
  ✓ Compiled successfully in 5.0s
  ✓ Generating static pages (11/11)
  ```
  `/risk-map` built at `6.32 kB` (`110 kB` First Load JS).

---

## 4. Manual Browser Checks Required & Known Limitations
1. **Manual Browser Verification**: Because local HTTP port probing and browser automation were not executed inside the sandbox, manually verify in a local browser (`npm run dev` + `uvicorn`):
   - OSM tiles render cleanly with visible `© OpenStreetMap contributors` attribution.
   - Clicking the map updates coordinates and flags points outside `[6.40–6.95°N, 79.90–80.70°E]` as outside the study area.
   - Fullscreen and "Zoom to Study Area" buttons operate smoothly on desktop and mobile viewports.
2. **Screenshots**: No browser screenshots were captured in this session.
3. **Data Limitations**: Study-area polygon and 4 station markers remain unverified placeholders until official HydroSHEDS/Irrigation Dept/Copernicus DEM files are ingested.
