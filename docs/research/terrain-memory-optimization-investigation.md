# ClimateGuard AI: Terrain Memory Optimization Investigation

**Project Root:** `D:\ClimateGuard AI`  
**Investigation Date:** 2026-12-02  
**Status:** Investigation Only (No production code, datasets, cache files, or Docker configurations modified)

---

## 1. Baseline Docker Performance Measurements

Measured on `climateguard-ai:phase1` (`sha256:2576680be93feeb1974d622d26e2d2095db14eccd9a0584506af95312b2c415a`) processing `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc` (`1,980 × 2,880` = `5,702,400` pixels):

- **Container Startup (to `/api/v1/health` HTTP 200):** `1.121s`
- **Cold Terrain Generation (`GET /api/v1/gis/terrain`, no cache):** `29.30s` (`29,301.9 ms`)
- **Peak Container Memory:** **`997.00 MiB`** *(exceeds Render Free 512 MiB RAM limit)*
- **Settled Memory After Processing:** `127.20 MiB`
- **Cached Terrain Requests (10 sequential):** `1.92 ms` min, **`2.61 ms` median**, `10.35 ms` avg, `27.22 ms` max

---

## 2. Current Processing Pipeline

`TerrainService.refresh_terrain_cache()` (`backend/src/gis/terrain_service.py`, lines 163–217) executes the following sequence synchronously on a cache miss:

1. `processor.load_dem(dem_path)` → `_load_ascii_grid()` (`spatial_processor.py:178–237`)
2. `processor.inspect_dem(dem_ds)` (`spatial_processor.py:239–271`)
3. `processor.calculate_slope_degrees(dem_ds)` → `_horn_gradients()` (`spatial_processor.py:357–403`)
4. `processor.calculate_aspect_degrees(dem_ds)` → `_horn_gradients()` (`spatial_processor.py:405–440`)
5. `processor.condition_dem_priority_flood(dem_ds, epsilon=1e-5)` (`spatial_processor.py:651–738`)
6. `processor.calculate_flow_accumulation(conditioned_ds)` → `calculate_d8_flow_direction()` + Kahn's topological sort (`spatial_processor.py:586–649`, `740–817`)
7. `processor.calculate_twi(slope_ds, flow_acc_ds.data)` (`spatial_processor.py:442–494`)
8. `processor.extract_value_at_coordinate(...)` for all 9 stations while all 6 `RasterDataset` objects (`dem_ds`, `slope_ds`, `aspect_ds`, `conditioned_ds`, `flow_acc_ds`, `twi_ds`) remain in scope.

---

## 3. Memory Allocation Inventory (`1,980 × 2,880` = `5,702,400` Pixels)

Reference single-array footprints for `N = 5,702,400`:
- `float32` / `int32`: `21.75 MiB` (`22.81 MB`)
- `float64`: `43.51 MiB` (`45.62 MB`)
- `bool` / `bytearray(N)`: `5.44 MiB`

| Stage | File & Lines | Major Allocations | Estimated Peak (MiB) |
|---|---|---|---:|
| **1. ASCII Grid Load** | `spatial_processor.py:180–215` | `lines` list of ~1,987 strings (~45 MiB) + `rows` (`list[list[float]]` of 5.70M Python `float`s, ~174 MiB) + `arr` (`float32`, 21.75 MiB) + `np.where` temporary (~22–44 MiB) | **~260–285 MiB** |
| **2. DEM Inspection** | `spatial_processor.py:242–252` | `valid_mask` (`bool`, 5.44 MiB) + `valid_vals` (`float32`, 21.74 MiB) + `dem_ds` (21.75 MiB) | **~49 MiB** |
| **3. Slope & Aspect** | `spatial_processor.py:357–440` | `_horn_gradients` allocates `z`, `dz_dx`, `dz_dy` in `float64` (3 × 43.51 = 130.5 MiB) **twice** (once for slope, once for aspect) + output `slope_deg` (21.75 MiB) & `aspect` (21.75 MiB) | **~195 MiB** |
| **4. Priority-Flood** | `spatial_processor.py:669–723` | `z = dataset.data.astype(np.float64).copy()` (redundant `.copy()` = 2 × 43.51 MiB transient) + `visited` (`bytearray`, 5.44 MiB) + `valid` (5.44 MiB) + `heap` of `(float, int)` Python tuples (~50–150 MiB) + retained `dem_ds`, `slope_ds`, `aspect_ds` (65.3 MiB) | **~220–320 MiB** |
| **5. D8 & Flow Accumulation** | `spatial_processor.py:586–649`, `740–817` | **Retained:** `dem_ds`, `slope_ds`, `aspect_ds`, `conditioned_ds` (~109 MiB). **D8/Kahn NumPy:** `fdir_ds`, `target`, `indegree`, `fdir_int`, `r_idx`, `c_idx`, `acc` (~179 MiB). **4 Python lists (`.tolist()`):** `target_list` (~196 MiB), `indeg_list` (~196 MiB), `acc_list` (~174 MiB), `queue` (~100–170 MiB). | **~950–1,020 MiB** *(Matches 997 MiB observed!)* |
| **6. TWI** | `spatial_processor.py:469–479` | `specific_contributing_area`, `slope_rad`, `tan_beta` (`float64`, 3 × 43.51 = 130.5 MiB) + `twi` (`float32`, 21.75 MiB) + retained rasters (~131 MiB) | **~285 MiB** |

---

## 4. Primary Causes of the 997 MiB Peak

1. **Four Simultaneous 5.70M-Element Python Lists in `calculate_flow_accumulation()` (`spatial_processor.py:785–802`):** Calling `.tolist()` on `target`, `indegree`, and `acc` plus growing `queue` boxes 5.70M integers/floats into Python heap objects (**~666–736 MiB**), while the underlying NumPy arrays (`~179 MiB`) and all upstream rasters (`~109 MiB`) remain in memory.
2. **Python `list[list[float]]` Parsing in `_load_ascii_grid()` (`spatial_processor.py:206–210`):** Parsing 5.70M floats into nested Python lists before constructing `np.array` creates a **~260–285 MiB** spike during file load.
3. **All 6 `RasterDataset` Objects Held Simultaneously in `TerrainService.refresh_terrain_cache()` (`terrain_service.py:172–217`):** `dem_ds`, `slope_ds`, `aspect_ds`, `conditioned_ds`, `flow_acc_ds`, and `twi_ds` are not released until all station extractions finish.
4. **Redundant `float64` Copies:** `condition_dem_priority_flood` (`line 669`) calls `.astype(np.float64).copy()` (`.astype` already allocates a new array), and `_horn_gradients` (`line 363`) is invoked twice (`slope` and `aspect`).

---

## 5. Safe Optimization Opportunities (Preserving Exact Formulas & Tolerances)

| Priority | Optimization | Location | Est. Peak Reduction | Scientific / Numerical Impact |
|---|---|---|---|---|
| **1 (Highest)** | **Replace `.tolist()` Python lists in `calculate_flow_accumulation()`** with a vectorized NumPy level-by-level topological wave (`np.add.at` on `indegree == 0` frontier) and `del fdir_int, r_idx, c_idx, fdir_ds` before the loop. | `spatial_processor.py:765–802` | **-600 to -700 MiB** | **Exact equivalence** (same `float64` DAG summation, same `float32` output, same `np.nan` NoData). |
| **2** | **Stream `_load_ascii_grid()` directly into a preallocated `np.float32` array** via `np.fromstring(line, dtype=np.float32, sep=" ")` and in-place `arr[arr == nodata] = np.nan`. | `spatial_processor.py:180–215` | **-200 to -230 MiB** (Stage 1) | **Zero numerical change** (identical `float32` values and `np.nan` masking). |
| **3** | **Release intermediate rasters early in `TerrainService.refresh_terrain_cache()`:** extract station `elev`/`slope`/`aspect` before hydrology, `del aspect_ds`, `del dem_ds`, and `del conditioned_ds` immediately after `calculate_flow_accumulation()`. | `terrain_service.py:172–217` | **-87 to -109 MiB** | **Zero numerical change** (only shortens object lifetimes). |
| **4** | **Remove redundant `.copy()` in `condition_dem_priority_flood`** (`dataset.data.astype(np.float64)` already copies) and share `_horn_gradients` between slope and aspect. | `spatial_processor.py:357–440`, `669` | **-43 to -87 MiB** transient | **Zero numerical change**. |
| **5** | **Pre-populate `cache_dem_sha256` in `kalu_ganga_terrain_summary.json`** before/during Docker build. | `data/geo/dem/kalu_ganga_terrain_summary.json` | Eliminates cold recomputation (~127 MiB steady state) | **Zero numerical change**. |

### Why Tiled/Windowed Processing Is Not Recommended for Priority-Flood / D8
While 3×3 Horn slope/aspect can be tiled with a 1-pixel halo, **Priority-Flood and D8 flow accumulation are global hydrological graph algorithms**. Tiling them without complex cross-tile depression/spillover reconciliation alters drainage paths across tile boundaries. Because Optimizations 1–4 already reduce peak memory from **997 MiB to an estimated ~180–220 MiB** (well below Render Free's 512 MiB limit), global exactness should be preserved without tiling.

---

## 6. Recommended Implementation Plan

1. **Step 1:** Pre-populate `cache_dem_sha256` in the runtime cache (immediate Render Free OOM protection).
2. **Step 2:** Implement **Optimization 1** (NumPy topological wave in `calculate_flow_accumulation`) and verify bit-for-bit / `1e-5` equivalence against existing `test_spatial_processor.py` and `test_geospatial_integration.py` plus a comparison on the real `kalu_ganga_copernicus_glo30_clipped.asc` station outputs.
3. **Step 3:** Implement **Optimizations 2, 3, and 4** (`_load_ascii_grid` streaming, early `del`, remove `.copy()`), then re-measure cold-start peak memory in Docker (`docker stats`).
