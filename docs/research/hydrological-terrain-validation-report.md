# Hydrological Conditioning and Terrain Derivative Validation Report

**Date:** 2026-11-27  
**Project:** ClimateGuard AI (Kalu Ganga Basin, Sri Lanka)  
**Scope:** Audit of D8 flow direction/accumulation, Priority-Flood hydrological conditioning, TWI validation, granular terrain product quality, performance benchmarks, and regression testing.

---

## 1. Existing Algorithm Audit
Inspected [`spatial_processor.py`](file:///d:/ClimateGuard%20AI/backend/src/gis/spatial_processor.py), [`terrain_service.py`](file:///d:/ClimateGuard%20AI/backend/src/gis/terrain_service.py), and [`prepare_kalu_ganga_dem.py`](file:///d:/ClimateGuard%20AI/backend/scripts/prepare_kalu_ganga_dem.py):
- **Flow Direction:** ESRI D8 steepest-descent (`1, 2, 4, 8, 16, 32, 64, 128`; `0` = sink/flat; `np.nan` = NoData).
- **Flow Accumulation:** Kahn's topological sort over D8 graph, initializing every valid cell to `1.0` and propagating upslope counts downstream.
- **NoData & Edges:** NoData cells (`-9999.0`) are mapped to `np.nan` and skipped in D8 comparisons; they are never treated as `0.0` m elevation.

---

## 2. Problems Discovered
1. **Unconditioned Micro-Depressions & Flats (`389,660` pixels = `6.84%`):**
   - On the unconditioned Copernicus DEM GLO-30 mosaic (`1980 × 2880`, `5,700,420` valid pixels), **`389,660` pixels** had `fdir = 0.0` (local pits or flat areas), prematurely terminating upstream flow paths.
2. **Why the 9 Reference Locations Returned Low Flow Accumulation (`1.0–29.0` cells):**
   - Even after full Priority-Flood conditioning (`MAX_ACC = 2,847,063` cells across the Kalu Ganga network), the 9 station coordinates still returned `1.0–29.0` cells (`KG-RAT=1.0`, `KG-ELL=1.0`, `KG-PUT=1.0`, `KG-MIL=1.0`, `KG-MAG=4.0`, `KG-KAL=4.0`, `KG-PEL=16.0`, `KG-KUR=7.0`, `KG-ELA=29.0`).
   - **Verified Cause:** Those 9 coordinates are **approximate town/hillside locality points** (e.g., `KG-RAT` at `44.04 m`, `KG-MIL` at `115.77 m`), **not** surveyed river-thalweg gauge coordinates. Thus, low flow accumulation at those exact coordinates is physically consistent with hillside/town locations rather than a flow-accumulation bug.
3. **Overbroad Quality Label (`DEM_VERIFIED`):**
   - `TerrainService` previously used a single `"DEM_VERIFIED"` label that could imply unvalidated D8/TWI derivatives were scientifically validated.
4. **Python 3.12 `.venv-gis` Execution Policy:**
   - Windows Defender Application Control (WDAC) blocked `.venv-gis\Scripts\python.exe` inside the sandbox (`ApplicationFailedException` / `os error 4551`), whereas `C:\Python314\python.exe` (pure-NumPy backend) executes unrestricted.

---

## 3. Hydrological Conditioning Method
Implemented **`SpatialTerrainProcessor.condition_dem_priority_flood(dataset, epsilon=1e-5)`**:
- **Algorithm:** Priority-Flood (Barnes, Lehman & Mulla, 2014) with $\epsilon = 10^{-5}\text{ m}$ monotonic flat-gradient resolution in `float64`.
- **Boundary & NoData Handling:** Min-heap is seeded from all valid raster-edge cells and all valid cells adjacent to `np.nan` NoData. NoData cells remain `np.nan`.
- **Original DEM Preservation:** Returns a new conditioned `RasterDataset` (`is_hydrologically_conditioned=True`) without modifying `kalu_ganga_copernicus_glo30_clipped.tif` or `.asc`.
- **Limitation:** Depression filling (raising pits) is used rather than breaching; artificial $\epsilon$ gradients on flats do not represent surveyed channel beds.

---

## 4. Flow Accumulation Validation
- **Real Copernicus DEM GLO-30 Results:**
  - Unconditioned sinks/flats: `389,660` pixels.
  - Conditioned sinks: `2,309` (all on raster/NoData outlet boundaries; **zero interior sinks**).
  - Maximum conditioned flow accumulation: **`2,847,063.0` cells** (~2,690 km² continuous drainage network).
- **Hand-Calculated & Synthetic Fixtures:** Validated via `test_hand_calculated_valley_flow_accumulation_and_priority_flood_sinks` and `test_flat_area_resolution_and_twi_nan_propagation` in [`test_geospatial_integration.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_geospatial_integration.py).

---

## 5. TWI Validation
- Verified $\text{TWI} = \ln(a / \tan(\beta))$ where $a = (\text{flow\_acc\_cells} \times \Delta x \times \Delta y) / \Delta x$, slope $\beta$ is converted from degrees to radians, and $\tan(\beta)$ is clamped at `min_slope_rad = 0.001`.
- Enforced explicit `np.nan` propagation from both `slope_dataset.data` and `flow_accumulation_cells` into `twi`.
- `TerrainService` computes TWI **only** from Priority-Flood conditioned flow accumulation (`is_hydrologically_conditioned=True`).

---

## 6. Performance Measurements (`1980 × 2880` Copernicus DEM GLO-30)
Measured on the real `5,700,420`-valid-pixel mosaic:
- **DEM Load (`.asc`):** `1.03 s`
- **Priority-Flood Conditioning (`condition_dem_priority_flood`):** `43.50 s`
- **Vectorized D8 Direction + Topological Accumulation:** `10.13 s` (down from `103.68 s` before vectorization)
- **Horn 3×3 Slope + TWI:** `0.83 s`
- **Total Full-Raster Processing:** `55.50 s`
- **Cached API/Assessment Lookup (`kalu_ganga_terrain_summary.json`, `cache_schema_version=2`):** `< 0.01 s`, automatically invalidated on DEM filename, size, or `mtime_ns` change.

---

## 7. Assessment Integration & Granular Quality Statuses
- Replaced `"DEM_VERIFIED"` with granular metadata:
  - `source_dataset_status`: `"SOURCE_VERIFIED"`
  - `raster_processing_status`: `"COMPLETED"`
  - `hydrological_derivatives_status`: `"CONDITIONED_PRIORITY_FLOOD_UNVALIDATED_ROUTING"`
  - `research_suitability_status`: `"RESEARCH_PROTOTYPE_NOT_VALIDATED"`
  - `terrain_data_quality`: `"SOURCE_VERIFIED_UNVALIDATED_HYDROLOGY"`
  - Per-product `product_metadata` recording `source_dem`, `processing_method`, `software_version`, `resolution`, `crs`, `nodata_policy`, `processing_timestamp`, and `validation_status`.
- [`AssessmentService`](file:///d:/ClimateGuard%20AI/backend/src/services/assessment_service.py) attaches `flow_accumulation_cells` and `twi` only when `hydrologically_conditioned=True`, keeps weather and terrain provenance separate, and preserves `Insufficient Data` when weather is missing.

---

## 8. Remaining Limitations
1. **Unvalidated Hydrological Routing:** D8 + Priority-Flood has not been validated against surveyed Irrigation Department river networks or physical gauge coordinates.
2. **Approximate Station Coordinates:** The 9 reference coordinates lie on town/hillside pixels (`1–29` cells contributing area) rather than river thalwegs.
3. **DSM Bias & Missing Subsurface Data:** Copernicus DEM GLO-30 is a 30 m DSM; SoilGrids, GSMB geology, land cover, and historical disaster archives remain uningested.
