# ClimateGuard AI: Terrain Array Lifecycle Optimization

**Project Root:** `D:\ClimateGuard AI`  
**Date:** 2026-12-05  
**Target Function:** `TerrainService.refresh_terrain_cache()` in `backend/src/gis/terrain_service.py`

---

## 1. Array Lifecycle Table (`1,980 × 2,880` = `5,702,400` Pixels)

| Array / Object | Dtype & Size | Created At | Last Used (Before) | Last Used (After) | Safe Release Point |
|---|---|---|---|---|---|
| `dem_ds` | `float32` (`21.75 MiB`) | `load_dem()` | End of station loop (all 9 stations) + metadata | `condition_dem_priority_flood(dem_ds)` | **`del dem_ds`** immediately after Priority-Flood (`dem_meta` saved first) |
| `aspect_ds` | `float32` (`21.75 MiB`) | `calculate_aspect_degrees()` | End of station loop | Station `aspect` extraction | **`del aspect_ds`** immediately after station `aspect` extraction (before slope/hydrology) |
| `slope_ds` | `float32` (`21.75 MiB`) | `calculate_slope_degrees()` | End of station loop | `calculate_twi(slope_ds, ...)` | **`del slope_ds`** immediately after `calculate_twi()` |
| `conditioned_ds` | `float64` (`43.51 MiB`) | `condition_dem_priority_flood()` | `conditioned_ds is not None` check | `calculate_flow_accumulation(conditioned_ds)` | **`del conditioned_ds`** immediately after `calculate_flow_accumulation()` (`is_conditioned` saved) |
| `flow_acc_ds` | `float32` (`21.75 MiB`) | `calculate_flow_accumulation()` | End of station loop | `calculate_twi(..., flow_acc_ds.data)` | **`del flow_acc_ds`** immediately after `calculate_twi()` |
| `valid_fa` | `float32` (`21.74 MiB`) | `flow_acc_ds.data[~np.isnan(...)]` | End of `if` block | `can_compute_twi` check | **`del valid_fa`** immediately before `calculate_twi()` |
| `twi_ds` | `float32` (`21.75 MiB`) | `calculate_twi()` | End of station loop | Station `twi` extraction | **`del twi_ds`** immediately after station `twi` extraction |

---

## 2. Implementation Summary

In `TerrainService.refresh_terrain_cache()` (`backend/src/gis/terrain_service.py:196–411`):

1. Captured `dem_meta = dem_ds.meta` and extracted station `elev` immediately after `inspect_dem(dem_ds)`.
2. Computed `aspect_ds`, extracted station `aspect`, and immediately executed `del aspect_ds` before `calculate_slope_degrees` and `condition_dem_priority_flood`.
3. Computed `slope_ds`, extracted station `slope`, and retained `slope_ds` only until `calculate_twi` completes.
4. Computed `conditioned_ds`, recorded `is_conditioned = True`, and immediately executed `del dem_ds` before `calculate_flow_accumulation`.
5. Computed `flow_acc_ds`, immediately executed `del conditioned_ds`, extracted station `flow_acc`, evaluated `can_compute_twi` and executed `del valid_fa` before `calculate_twi`.
6. Computed `twi_ds`, extracted station `twi`, and released `twi_ds`, `slope_ds`, and `flow_acc_ds`.
7. Updated metadata/cache writes (`dem_meta.is_synthetic`, `dem_meta.data_source`, etc.) to use `dem_meta` instead of `dem_ds.meta`.

---

## 3. Correctness & Equivalence Verification

Tested on a temporary copy of `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc` (`1,980 × 2,880`) against the captured baseline `TerrainService.refresh_terrain_cache()` output:

- **All 9 Stations (`KG-RAT`, `KG-ELL`, `KG-PUT`, `KG-MIL`, `KG-MAG`, `KG-KAL`, `KG-PEL`, `KG-KUR`, `KG-ELA`):** Identical `elevation_m`, `slope_degrees`, `aspect_degrees`, `flow_accumulation_cells`, `twi`, `missing_reasons`, and `terrain_data_quality`.
- **Inspection & Metadata:** Identical `inspection` stats (`valid_pixels=5700420`, `nodata_pixels=1980`, `min=-9.875`, `max=2192.044`, `mean=320.721`), `product_metadata`, `cache_dem_sha256`, `cache_dem_size`, and `hydrology_validated=False`.

---

## 4. Memory & Duration Benchmark (`tracemalloc` on Kalu Ganga DEM)

*(Note: `tracemalloc` instruments Python/Priority-Flood heap allocations, which increases absolute wall-clock duration compared to uninstrumented runs.)*

| Metric | Baseline (Before Lifecycle Opt) | Optimized (Early `del`) | Change |
|---|---:|---:|---:|
| **`tracemalloc` Peak Memory** | `385.66 MiB` | **`363.90 MiB`** | **-21.76 MiB (-5.6%)** |
| **Final Memory** | `1.08 MiB` | **`1.08 MiB`** | Output JSON cache only |
| **`tracemalloc` Duration** | `273.709 s` | **`258.846 s`** | **-14.86 s (-5.4%)** |

Combined across all three optimizations (`D8 flow accumulation` + `ASCII DEM loader` + `Array lifecycle`), `tracemalloc` peak memory for the full `1,980 × 2,880` terrain pipeline is **`363.90 MiB`** (down from the **`997.00 MiB`** Docker peak observed before optimizations).

---

## 5. Regression Tests

- Full backend test suite (`python -m pytest`): **139 passed**, 0 failed, 0 skipped (`127` in `tests --ignore=tests/test_assistant.py` + `12` in `tests/test_assistant.py` with `OLLAMA_TIMEOUT_SECONDS=2`).

---

## 6. Remaining Limitations

- Priority-Flood (`condition_dem_priority_flood`) still uses a Python `heapq` of `(float, int)` tuples, which accounts for the remaining `~363.90 MiB` peak during `refresh_terrain_cache()`.
- Docker container peak memory (`docker stats`) has not yet been re-measured in a rebuilt container (Docker was not rebuilt in this task).
