# National Risk Map — Final UI Consistency and Boundary Corrections Report

**Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Scope:** Resolution of the two minor observations from [`national-risk-map-acceptance-audit.md`](file:///d:/ClimateGuard%20AI/docs/research/national-risk-map-acceptance-audit.md).

---

## 1. Issue 1: Global Application Header Consistency

- **Before:** [`AppShell.tsx`](file:///d:/ClimateGuard%20AI/frontend/src/components/AppShell.tsx) displayed `Kalu Ganga Basin (Ratnapura & Kalutara) • Research Prototype` in the global top `<header>` bar and `Study Area: Kalu Ganga Basin (Approximate AOI)` in the sidebar footer across all routes.
- **Correction:** Updated the global header subtitle to **`Sri Lanka • National Flood & Landslide Research Prototype`** and updated the sidebar footer to `Geographic Scope: Sri Lanka (Kalu Ganga Local Focus)`, preserving Kalu Ganga-specific labels on local research pages.
- **Verification:** Live browser check on `http://127.0.0.1:3000/risk-map` (`final_step_40.png`) confirmed the global header and sidebar footer on Desktop (`1440×900`) and Mobile (`390×844`) with `0` horizontal overflow, `0` console errors, and `0` HTTP `4xx`/`5xx` API errors.

---

## 2. Issue 2: Sri Lanka National Boundary (`lka_admin0_simplified.geojson`) Chord Artefact

- **Before (Root Cause Confirmed):** Inspection against the original [`lka_admin0.geojson`](file:///d:/ClimateGuard%20AI/data/raw/administrative_boundaries/geojson_extracted/lka_admin0.geojson) (`391` MultiPolygon parts, `278,940` vertices, `max_seg_deg = 0.0106°`, `0` unclosed rings) revealed that the previous [`lka_admin0_simplified.geojson`](file:///d:/ClimateGuard%20AI/data/geo/boundaries/lka_admin0_simplified.geojson) contained **two `2.6505°` (~294 km) chord segments** in polygon `(0, 0)` connecting `[80.21093, 9.83517]` (Jaffna) directly to `[79.83167, 7.21195]` (western coast) because naive Douglas-Peucker ran directly on a closed ring where `ring[0] == ring[-1]`.
- **Correction:** Regenerated [`lka_admin0_simplified.geojson`](file:///d:/ClimateGuard%20AI/data/geo/boundaries/lka_admin0_simplified.geojson) from the untouched original `lka_admin0.geojson` using **antipodal-split Douglas-Peucker** (`tol = 0.001° ~111 m`), splitting each closed ring at its farthest antipodal vertex before simplifying the two open halves and re-closing cleanly.
- **Geometry Validation Results (After):**
  - `type`: `MultiPolygon`, `parts`: `391`, `unclosed_rings`: `0`
  - `original_vertices`: `278,940` -> `simplified_vertices`: `22,362` (`815,045` bytes)
  - `max_seg_deg`: **`0.1044°`** (down from `2.6505°`; **`0` diagonal chords**)
  - Original CRS (`EPSG:4326`) and all feature properties preserved.
- **Operational Note:** The pre-existing external `uvicorn` process on port `8000` (`PID 14016`, started prior to this session) retained its in-memory `_national_cache` until that external process is restarted; fresh FastAPI `TestClient` execution confirms the updated GeoJSON is served cleanly.

---

## 3. Files Changed & Tests Executed

- **Modified:** [`AppShell.tsx`](file:///d:/ClimateGuard%20AI/frontend/src/components/AppShell.tsx), [`lka_admin0_simplified.geojson`](file:///d:/ClimateGuard%20AI/data/geo/boundaries/lka_admin0_simplified.geojson), [`test_national_risk_map.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_national_risk_map.py)
- **Created:** [`national-map-final-corrections-report.md`](file:///d:/ClimateGuard%20AI/docs/research/national-map-final-corrections-report.md)
- **Backend Tests:** `python -m pytest tests/test_national_risk_map.py tests/test_baseline_evaluation.py tests/test_weather_explorer.py -v` -> **`22/22` passed in `3.74s`** (and `11/11` passed in `2.20s` after adding the `max_seg < 0.25°` chord-free ADM0 assertion).
- **Frontend Checks:** `npm run typecheck` (`0` errors), `npm run lint` (`0` warnings/errors), clean `npm run build` (`exit code 0`), and live Desktop/Mobile browser verification (`final_step_40.png`).
