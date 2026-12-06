# Geospatial Data Integration and Terrain Intelligence Report

**Date:** 2026-11-27  
**Project:** ClimateGuard AI (Kalu Ganga Basin, Sri Lanka)  
**Status:** **Real Copernicus DEM GLO-30 Acquired & Validated** (in separate Python 3.12 GIS environment + pure-NumPy backend)

---

## 1. Python 3.12 GIS Environment Setup
Because the main application runtime uses Python `3.14.7` (`numpy` only, no prebuilt `rasterio`/`geopandas` wheels), a dedicated Python `3.12.14` virtual environment (`.venv-gis`) was created using `uv`:

```powershell
uv python install 3.12
uv venv .venv-gis --python 3.12
uv pip install --python .venv-gis\Scripts\python.exe rasterio pyproj geopandas numpy pytest
```

Installed GIS packages in `.venv-gis`:
- `rasterio==1.5.2`, `pyproj==3.8.0`, `geopandas==1.2.0`, `shapely==2.2.0`, `pyogrio==0.13.0`, `numpy==2.5.5`, `pytest==9.2.0`.

---

## 2. Dataset Sources, Acquisition & Licensing

| Dataset | Filename(s) in `data/geo/dem/` | Resolution & CRS | Coverage / Bounds | Elevation Range & Units | License / Attribution |
|---|---|---|---|---|---|
| **Copernicus DEM GLO-30 (DGED/COG)** | `Copernicus_DSM_COG_10_N06_00_E079_00_DEM.tif` (`2,995,555` bytes) | `0.00027778°` (~30.8 m), `EPSG:4326` | `78.9999°E–79.9999°E`, `6.0001°N–7.0001°N` (`3600×3600`) | `-9.87 m` to `92.40 m` (EGM2008, `float32`) | Copernicus DEM License (ESA / Airbus) |
| **Copernicus DEM GLO-30 (DGED/COG)** | `Copernicus_DSM_COG_10_N06_00_E080_00_DEM.tif` (`47,653,237` bytes) | `0.00027778°` (~30.8 m), `EPSG:4326` | `79.9999°E–80.9999°E`, `6.0001°N–7.0001°N` (`3600×3600`) | `-21.44 m` to `2510.30 m` (EGM2008, `float32`) | Copernicus DEM License (ESA / Airbus) |
| **Clipped Kalu Ganga AOI Mosaic** | `kalu_ganga_copernicus_glo30_clipped.tif` (`19.88 MB`) & `.asc` (`43.03 MB`) | `~30.8 m` (`0.000278°`), `EPSG:4326` | `79.90°E–80.70°E`, `6.40°N–6.95°N` (`1980×2880`, `5,700,420` valid, `1,980` nodata) | `-9.87 m` to `2192.04 m` (EGM2008, `nodata=-9999.0`) | Derived from Copernicus DEM GLO-30 (ESA / Airbus) |

- **Distribution Source:** AWS Open Data Copernicus DEM Registry (`https://copernicus-dem-30m.s3.amazonaws.com/`).
- **Preprocessing Script:** `backend/scripts/prepare_kalu_ganga_dem.py` (merged both tiles via `rasterio.merge.merge`, clipped to `KALU_GANGA_BBOX`, preserved `nodata=-9999.0`).

---

## 3. DEM Processing Methodology & Station Validation Results
Processed via [`SpatialTerrainProcessor`](file:///d:/ClimateGuard%20AI/backend/src/gis/spatial_processor.py) and [`TerrainService`](file:///d:/ClimateGuard%20AI/backend/src/gis/terrain_service.py):
- **Slope & Aspect:** Horn (1981) 3×3 gradients (`calculate_slope_degrees`, `calculate_aspect_degrees`).
- **Flow Direction & Accumulation:** Vectorized D8 steepest-descent (`calculate_d8_flow_direction`) and topological accumulation (`calculate_flow_accumulation`). *(Not hydrologically sink-filled; unvalidated for hydrological routing.)*
- **TWI:** $\ln(a / \tan(\beta))$ computed from valid slope and positive D8 flow accumulation.

### Extracted Station Terrain Values (Real Copernicus DEM GLO-30)
*(All 9 coordinates remain approximate town/locality reference points, `is_verified_physical_gauge=False`.)*

| Station ID | Elevation (m) | Slope (°) | Aspect (°) | D8 Flow Acc (cells) | TWI | Quality |
|---|---:|---:|---:|---:|---:|---|
| `KG-RAT` | `44.04` | `15.61` | `157.06` | `1.0` | `4.705` | `DEM_VERIFIED` |
| `KG-ELL` | `58.71` | `14.84` | `68.98` | `1.0` | `4.758` | `DEM_VERIFIED` |
| `KG-PUT` | `12.82` | `2.66` | `204.36` | `1.0` | `6.498` | `DEM_VERIFIED` |
| `KG-MIL` | `115.77` | `23.53` | `157.01` | `1.0` | `4.261` | `DEM_VERIFIED` |
| `KG-MAG` | `45.83` | `17.44` | `320.52` | `4.0` | `5.974` | `DEM_VERIFIED` |
| `KG-KAL` | `6.05` | `2.43` | `65.37` | `4.0` | `7.977` | `DEM_VERIFIED` |
| `KG-PEL` | `145.50` | `8.04` | `52.56` | `16.0` | `8.160` | `DEM_VERIFIED` |
| `KG-KUR` | `29.18` | `8.04` | `4.40` | `7.0` | `7.333` | `DEM_VERIFIED` |
| `KG-ELA` | `118.95` | `13.88` | `52.27` | `29.0` | `8.195` | `DEM_VERIFIED` |

---

## 4. Risk-Engine & API Integration
- [`AssessmentService`](file:///d:/ClimateGuard%20AI/backend/src/services/assessment_service.py) integrates `TerrainService.get_station_terrain(station_id)` into `assess_flood_automatic` and `assess_landslide_automatic`, keeping terrain features separate from weather features and tagging them `ProvenanceLabel.SATELLITE_ESTIMATED`.
- Verified on `KG-RAT` with real DEM + collected Open-Meteo weather:
  - `assess_flood_automatic('KG-RAT')`: `Low` (`available_features` includes `elevation_m`, `slope_degrees`, `flow_accumulation_cells`; `terrain_metadata.terrain_data_quality='DEM_VERIFIED'`).
  - `assess_landslide_automatic('KG-RAT')`: `Moderate` (`available_features` includes `twi`, `slope_degrees`, `elevation_m`, `aspect_degrees`; `unverified_terrain_information=False`).
- Provisional weights and thresholds were **not** changed; composite indices remain uncalibrated prototype indicators, not probabilities.

---

## 5. Test Results
- **Main Backend (`python -m pytest -q`):** **`118 passed`**.
- **Python 3.12 GIS Environment (`.venv-gis\Scripts\python.exe -m pytest backend/tests/test_geospatial_integration.py backend/tests/test_spatial_processor.py -q`):** Passed.
- **Frontend:** `npm --prefix frontend run typecheck`, `npm --prefix frontend run lint`, and `npm --prefix frontend run build` passed.

---

## 6. Remaining Limitations
1. **D8 Flow Accumulation Without Sink Treatment:** Simple D8 steepest descent without depression filling (pending WhiteboxTools / HydroSHEDS).
2. **DSM Canopy/Urban Bias:** Copernicus DEM GLO-30 is a Digital Surface Model; 30 m grid smooths steep <15 m road-cut slopes.
3. **Unverified AOI & Schematic River:** `kalu_ganga_basin.geojson` (`is_verified_watershed=False`) and `KALU_GANGA_MAIN_STEM` remain approximate placeholders.
4. **Missing Soil/Geology/Historical Layers:** SoilGrids 250m, GSMB geology, ESA WorldCover 10m, and official historical disaster archives remain uningested.
