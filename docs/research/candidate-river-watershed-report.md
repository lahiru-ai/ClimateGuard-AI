# Candidate River Network & Watershed Data Report

**Date:** 2026-11-27  
**Project:** ClimateGuard AI (Kalu Ganga Basin, Sri Lanka)  
**Status:** **Integrated as Explicitly Labelled `hydrosheds_candidate` Layers** (`is_official_government_data=false`, `is_verified_river_geometry=false`, `is_verified_watershed=false`)

---

## 1. Download & Integrity Verification Summary

| Dataset | Source & URL | File Size | ZIP Integrity (`testzip`) | Extraction Path | Status |
|---|---|---|---|---|---|
| **HydroRIVERS v1.0 (Asia)** | WWF / HydroSHEDS (`https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_as_shp.zip`) | `90,510,995` bytes | `BAD_FILE: None` (Pass) | `data/geo/rivers/raw/hydrorivers_v10_as/` | **SUCCESS** |
| **HydroBASINS v1.c Level 08 (Asia)** | WWF / HydroSHEDS (`https://data.hydrosheds.org/file/hydrobasins/standard/hybas_as_lev08_v1c.zip`) | `34,308,015` bytes | `BAD_FILE: None` (Pass) | `data/geo/watersheds/raw/hybas_as_lev08_v1c/` | **SUCCESS** |
| **Geofabrik Sri Lanka OSM** | Geofabrik (`sri-lanka-latest-free.gpkg.zip` / `.shp.zip`) | `0` bytes | N/A | N/A | **FAILED / STALLED** (cancelled after timeout with 0 bytes written) |

---

## 2. Layer, CRS, Attribute & Candidate Inspection

### A. HydroRIVERS v1.0 (`HydroRIVERS_v10_as.shp`)
- **CRS:** `EPSG:4326` (`GCS_WGS_1984`, `D_WGS_1984`)
- **Resolution & Limitations:** Derived from 15 arc-second (~500 m) HydroSHEDS DEM. Does **not** contain river names; omits headwater streams below threshold; represents model-derived flowlines, not surveyed Sri Lanka Irrigation Department river centrelines.
- **License & Attribution:** HydroSHEDS Open License / CC-BY 4.0 (World Wildlife Fund / Lehner & Grill, 2013).
- **Total Features (Asia):** `1,428,959`
- **Features Overlapping Kalu Ganga AOI (`79.90°E–80.70°E`, `6.40°N–6.95°N`):** `756` (spanning 10 distinct `MAIN_RIV` networks).
- **Primary Kalu Ganga Candidate (`MAIN_RIV=41407423`):**
  - **`403` connected river segments** draining to coastal outlet `HYRIV_ID=41407423` (`NEXT_DOWN=0`) at `(79.9562°E, 6.5854°N)` — matching the Kalutara South Kalu Ganga estuary (`KG-KAL` at `79.9607°E, 6.5854°N`).
  - Outlet attributes: `UPLAND_SKM=2941.8 km²`, `DIS_AV_CMS=158.48 m³/s`, `ORD_STRA=5`, `DIST_UP_KM=116.2 km`, `HYBAS_L12=4120049010`.

### B. HydroBASINS v1.c Level 08 (`hybas_as_lev08_v1c.shp`)
- **CRS:** `EPSG:4326` (`GCS_WGS_1984`)
- **License & Attribution:** HydroSHEDS Open License / CC-BY 4.0 (Lehner & Grill, 2013).
- **Total Features (Asia):** `28,907`
- **Sub-basins Overlapping Kalu Ganga AOI:** `17`
- **Primary Kalu Ganga Candidate Basin (`MAIN_BAS=4080049010`):** **`9` connected sub-basins** (total `SUB_AREA = 2,942.4 km²`, outlet `UP_AREA = 2,942.0 km²`):
  - `4080049010` (Outlet, `NEXT_DOWN=0`, `SUB_AREA=347.1 km²`, `UP_AREA=2942.0 km²`, `PFAF_ID=45800121`)
  - `4081159030` (`NEXT_DOWN=4080049010`, `SUB_AREA=417.7 km²`, `UP_AREA=1680.2 km²`, `PFAF_ID=45800123`)
  - `4081159050` (`NEXT_DOWN=4080049010`, `SUB_AREA=914.9 km²`, `PFAF_ID=45800122`)
  - `4081158830` (`NEXT_DOWN=4081159030`, `SUB_AREA=250.8 km²`, `PFAF_ID=45800124`)
  - `4081158840` (`NEXT_DOWN=4081159030`, `SUB_AREA=49.5 km²`, `UP_AREA=1011.5 km²`, `PFAF_ID=45800125`)
  - `4081158930` (`NEXT_DOWN=4081158840`, `SUB_AREA=41.3 km²`, `UP_AREA=692.7 km²`, `PFAF_ID=45800127`)
  - `4081158940` (`NEXT_DOWN=4081158840`, `SUB_AREA=269.6 km²`, `PFAF_ID=45800126`)
  - `4081158960` (`NEXT_DOWN=4081158930`, `SUB_AREA=293.3 km²`, `PFAF_ID=45800129`)
  - `4081158950` (`NEXT_DOWN=4081158930`, `SUB_AREA=358.2 km²`, `PFAF_ID=45800128`)

### C. HydroRIVERS vs. OSM Comparison
- **HydroRIVERS v1.0:** Hydrologically connected (`NEXT_DOWN`, `MAIN_RIV`, `ORD_STRA`, `DIS_AV_CMS`, `UPLAND_SKM`), ~500 m coarse grid derivation, no river names.
- **OSM (Geofabrik / Overpass):** Could not be acquired in this session (`Overpass 502`, `Geofabrik stalled at 0 bytes`), so independent OSM name/attribute cross-comparison remains pending.

---

## 3. Candidate `EPSG:32644` Proximity (`MAIN_RIV=41407423`)
*(All 9 stations are approximate town/locality points, `is_verified_physical_gauge=False`. Candidate distances only — not yet promoted to verified status.)*

| Station ID | Nearest `HYRIV_ID` | Distance (m, `EPSG:32644`) | `ORD_STRA` | `DIS_AV_CMS` (m³/s) | Provenance |
|---|---:|---:|---:|---:|---|
| `KG-RAT` | `41407028` | `549.8` | `3` | `13.15` | `hydrosheds_candidate` |
| `KG-ELL` | `41406651` | `521.1` | `2` | `1.74` | `hydrosheds_candidate` |
| `KG-PUT` | `41406970` | `130.3` | `5` | `87.10` | `hydrosheds_candidate` |
| `KG-MIL` | `41407361` | `1174.4` | `4` | `36.06` | `hydrosheds_candidate` |
| `KG-MAG` | `41407612` | `977.2` | `2` | `3.00` | `hydrosheds_candidate` |
| `KG-KAL` | `41407423` | `349.2` | `5` | `158.48` | `hydrosheds_candidate` |
| `KG-PEL` | `41407203` | `783.1` | `2` | `1.41` | `hydrosheds_candidate` |
| `KG-KUR` | `41406550` | `0.0` | `1` | `0.86` | `hydrosheds_candidate` |
| `KG-ELA` | `41407142` | `1022.7` | `1` | `0.12` | `hydrosheds_candidate` |

---

## 4. Integration & Validation Summary
- **Processed Candidate Files (Original Raw Shapefiles Preserved Unchanged):**
  - `data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson`: `403` connected segments (`MAIN_RIV=41407423`, outlet `41407423`, `0` unconnected segments, `name=null` preserved without invention).
  - `data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson`: `9` connected sub-basins (`MAIN_BAS=4080049010`, outlet `4080049010`, total `SUB_AREA=2,942.4 km²`).
- **API & Map Separation:** `RiverWatershedService`, `GET /api/v1/gis/rivers`, `GET /api/v1/gis/watershed`, and `LeafletRiskMap` expose `candidate_geojson` / `candidate_watershed` separately from `verified_geojson` (`features: []`) and `watershed_boundary_verified=false`.
- **Risk Engine:** Provisional weights and thresholds remain unchanged; `is_verified_river_geometry=false` is preserved in `AssessmentService`.
## 5. End-to-End Verification Results (2026-11-27)
- **Backend API Verification:** Verified `GET /api/v1/gis/rivers` (`403` candidate features, `0` verified features, `river_provenance="hydrosheds_candidate"`), `GET /api/v1/gis/watershed` (`9` candidate sub-basins, `2,942.4 km²`, `watershed_boundary_verified=false`), `GET /api/v1/gis/terrain` (`SOURCE_VERIFIED_UNVALIDATED_HYDROLOGY`), `GET /api/v1/weather/summary` (`9/9` stations), and `POST /api/v1/assessments/flood/automatic` (`is_verified_river_geometry=false`).
- **Production Build Investigation (`.next` EPERM):** Confirmed no stale Node processes were running; removing the locked/stale `frontend/.next` cache resolved the `EPERM: operation not permitted, mkdir` error, and `npm --prefix frontend run build` succeeded (`13/13` static pages built).
- **Live Browser Verification (`http://127.0.0.1:3000`):** Inspected `/`, `/risk-map`, and `/data-sources` across desktop (`1280×800`) and mobile (`390×844`) viewports with `0` console errors and `0` failed requests. Confirmed `403` cyan HydroSHEDS river lines, `9` violet dashed HydroBASINS polygons, `1` sky dashed Approximate AOI polygon, `0` duplicate SVG paths, and accurate legend labels. Fixed `break-all` wrapping on `/data-sources` and dynamic Copernicus DEM reporting in `get_data_availability()`.
- **Regression Suite:** `python -m pytest -q` (`126 passed`), `tsc --noEmit` (`0` errors), and `next lint` (`0` warnings/errors) all passed.

