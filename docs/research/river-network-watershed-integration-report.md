# River Network and Watershed Intelligence Report

**Date:** 2026-11-27  
**Project:** ClimateGuard AI (Kalu Ganga Basin, Sri Lanka)  
**Status:** Processing, Projected Proximity, API, and Map Architecture Implemented & Tested; **Authoritative River & Watershed Datasets Unavailable Locally**

---

## 1. Investigation of Authoritative Datasets

| Source | Publisher | Resolution / Scale | CRS | Geographic Coverage | License / Attribution | Acquisition Attempt & Known Limitations |
|---|---|---|---|---|---|---|
| **Sri Lanka Irrigation Department** | Department of Irrigation (Hydrology Division) | Basin / gauge scale | Local / WGS84 | Kalu Ganga Basin | Official Government Data (Restricted) | Not published for open machine-readable download; requires formal institutional request. |
| **Sri Lanka Survey Department** | Survey Department of Sri Lanka | 1:10,000 / 1:50,000 | SL99 / Kandawala / WGS84 | National | Proprietary / Restricted | No public open GeoJSON/Shapefile download available. |
| **HydroSHEDS / HydroBASINS v1.c (Level 08) & HydroRIVERS v1.0** | World Wildlife Fund (WWF) / HydroSHEDS | 15 arc-second (~500 m) | `EPSG:4326` | Global / Asia | HydroSHEDS Open License (CC-BY 4.0) | Automated `HEAD` requests to `data.hydrosheds.org` returned **`HTTP Error 403: Forbidden`**. Derived from 15 arc-sec SRTM; omits small tributaries. |
| **OpenStreetMap (Overpass API)** | OpenStreetMap Contributors | Community-mapped vector | `EPSG:4326` | Global | ODbL (NOT official government data) | `POST` query to `overpass-api.de/api/interpreter` returned **`HTTP Error 502: Bad Gateway`**. Community-mapped completeness varies. |

### Reproducible Manual Acquisition Procedure
1. **HydroRIVERS & HydroBASINS:** Download `HydroRIVERS_v10_as_shp.zip` and `hybas_as_lev08_v1c.zip` manually in a web browser from `https://www.hydrosheds.org/products/hydrorivers` and `https://www.hydrosheds.org/products/hydrobasins`, clip to `[79.90, 6.40, 80.70, 6.95]` in QGIS, export as GeoJSON (`EPSG:4326`), and place in `data/geo/rivers/` and `data/geo/watersheds/` respectively (setting `metadata.is_official_government_data: false`).
2. **Official Agency Data:** Request verified river-centreline and catchment boundary shapefiles from the Sri Lanka Irrigation Department / Survey Department and place clipped GeoJSONs in `data/geo/rivers/` and `data/geo/watersheds/` with `is_verified_watershed: true` and `is_official_government_data: true`.

---

## 2. Watershed Boundary Validation
- Inspected `data/geo/kalu_ganga_basin.geojson` (`StudyAreaValidator`): `is_verified_watershed=False` (schematic AOI placeholder).
- `RiverWatershedService.get_watershed_status()` inspects `data/geo/watersheds/` and, finding no verified boundary, retains `watershed_boundary_verified=False` and never promotes the bounding box or schematic AOI to an official watershed.

---

## 3. River Geometry Processing & Projected Proximity
Implemented [`RiverWatershedService`](file:///d:/ClimateGuard%20AI/backend/src/gis/river_watershed_service.py):
- **Geometry Validation & Repair:** Validates `LineString`/`MultiLineString` WGS84 coordinates, removes consecutive duplicate vertices (`repaired_duplicate_vertices`), rejects degenerate lines (`< 2` unique vertices), clips to `KALU_GANGA_BBOX`, and preserves original `source_id` / `HYRIV_ID` / `osm_id` without snapping or altering geometry.
- **Projected CRS (`EPSG:4326` → `EPSG:32644`):** `wgs84_to_utm44n()` projects coordinates to **WGS84 / UTM Zone 44N** (metres) for accurate Euclidean point-to-segment distance calculations (`nearest_river_distance_m`, `nearest_river_distance_km`).
- **Missing Geometry Policy:** When `data/geo/rivers/` has no genuine river GeoJSON, `river_network_available=False`, `nearest_river_distance_m=None`, and `ElevationService.KALU_GANGA_MAIN_STEM` is **never** used as verified evidence.

---

## 4. DEM and River Consistency
- Because genuine external river vector files could not be acquired in this session, vector-to-DEM channel alignment could not be empirically measured yet.
- The Priority-Flood conditioned Copernicus DEM GLO-30 (`MAX_ACC = 2,847,063` cells) provides the gridded drainage network for future side-by-side comparison once HydroRIVERS or Irrigation Dept centrelines are placed in `data/geo/rivers/`. Note that 30 m DSM canopy/bridge elevations can introduce vertical/horizontal offsets relative to surveyed channels.

---

## 5. Risk-Engine, API & Frontend Integration
- [`AssessmentService`](file:///d:/ClimateGuard%20AI/backend/src/services/assessment_service.py) attaches `river_metadata` separately from weather and terrain metadata, keeping `is_verified_river_geometry=False` and leaving provisional risk weights unchanged.
- Added `GET /api/v1/gis/rivers` and `GET /api/v1/gis/watershed` in [`routes.py`](file:///d:/ClimateGuard%20AI/backend/src/api/v1/routes.py).
- Updated [`LeafletRiskMap.tsx`](file:///d:/ClimateGuard%20AI/frontend/src/components/LeafletRiskMap.tsx), [`risk-map/page.tsx`](file:///d:/ClimateGuard%20AI/frontend/src/app/risk-map/page.tsx), and [`data-sources/page.tsx`](file:///d:/ClimateGuard%20AI/frontend/src/app/data-sources/page.tsx) to render river geometry **only** when `river_network_available=True` and clearly label the approximate AOI as unverified.

---

## 6. Test Results & Remaining Limitations
- **Backend Tests:** Verified via [`test_river_watershed_integration.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_river_watershed_integration.py) and full `pytest` suite.
- **Frontend:** Verified via `tsc --noEmit` and `next lint`.
- **Remaining Limitations:** Authoritative Sri Lanka Irrigation Dept / Survey Dept river and watershed boundaries are not yet available locally; HydroSHEDS (`403`) and Overpass (`502`) automated fetches failed; all 9 reference coordinates remain approximate locality points (`is_verified_physical_gauge=False`).
