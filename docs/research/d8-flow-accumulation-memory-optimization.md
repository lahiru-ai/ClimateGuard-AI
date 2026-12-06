# ClimateGuard AI: D8 Flow Accumulation Memory Optimization

**Project Root:** `D:\ClimateGuard AI`  
**Date:** 2026-12-02  
**Target Module:** `backend/src/gis/spatial_processor.py` (`SpatialTerrainProcessor.calculate_flow_accumulation`)

---

## 1. Implementation Summary

Replaced the Python-list-based Kahn topological sort (`.tolist()` on `target`, `indegree`, `acc`, and `queue`) in `calculate_flow_accumulation()` (`backend/src/gis/spatial_processor.py:740–817`) with a **pure-NumPy topological frontier wave**:

1. **D8 Target & Indegree Construction:**
   - Computes `src_pos = np.flatnonzero(valid & (fdir_int == code))` per direction code (`1, 2, 4, 8, 16, 32, 64, 128`) and derives `nr`, `nc` only on the active direction subset, eliminating full-raster `r_idx` and `c_idx` (`int32`, 43.50 MiB total) allocations.
   - Immediately releases `fdir_ds`, `fdir_flat`, and `fdir_int` once `target` (`int32`, 21.75 MiB) and `indegree` (`int32`, 21.75 MiB) are populated.
2. **NumPy Topological Frontier Propagation:**
   - Initializes `acc = np.where(valid, 1.0, np.nan)` (`float64`, 43.51 MiB) and `frontier = np.flatnonzero(valid & (indegree == 0)).astype(np.int32)`, then releases `valid`.
   - Each wave propagates `np.add.at(acc, dst_active, acc[src_active])` and `np.add.at(indegree, dst_active, -1)`, deduplicates downstream targets with `np.unique(dst_active)`, and advances `frontier = uniq_dst[indegree[uniq_dst] == 0]`.
   - Releases `target`, `indegree`, `frontier`, and `acc` immediately after casting `acc_arr = acc.astype(np.float32).reshape((rows, cols))`.

---

## 2. Algorithmic & Numerical Equivalence

In `float64` (53-bit significand, exact for integers up to $9 \times 10^{15}$), summing integer cell counts ($\le 5.7 \times 10^6$) is **exact** regardless of topological wave order. Casting to `float32` at the end preserves bit-for-bit identity with the original implementation.

| Test Case | Shape | Valid Pixels | NoData Mask Identical | Max Abs Diff | Mean Abs Diff | Differing Cells |
|---|---|---:|---|---:|---:|---:|
| `v_valley` (converging) | `(5, 5)` | 25 | `True` | `0.0` | `0.0` | `0 / 25` |
| `multi_outlet` | `(3, 5)` | 15 | `True` | `0.0` | `0.0` | `0 / 15` |
| `flat_sink` (Priority-Flood) | `(5, 5)` | 25 | `True` | `0.0` | `0.0` | `0 / 25` |
| `nodata_bounds` | `(4, 4)` | 4 | `True` | `0.0` | `0.0` | `0 / 4` |
| `disconnected` | `(2, 5)` | 8 | `True` | `0.0` | `0.0` | `0 / 8` |
| Synthetic `500×500` ramp | `(500, 500)` | 250,000 | `True` | `0.0` | `0.0` | `0 / 250000` |
| **Kalu Ganga Copernicus DEM** | **`(1980, 2880)`** | **5,700,420** | **`True`** | **`0.0`** | **`0.0`** | **`0 / 5700420`** |

Maximum flow accumulation on the Kalu Ganga DEM remained **`2,847,063.0`** cells.

---

## 3. Benchmark Results (Measured via `tracemalloc` & Wall Clock)

| Input | Metric | Baseline (`.tolist()`) | Optimized (NumPy Wave) | Change |
|---|---|---:|---:|---:|
| Synthetic `500×500` | Execution Time | `1.144 s` | **`0.149 s`** | **7.7× faster** |
| Synthetic `500×500` | `tracemalloc` Peak | `30.27 MiB` | **`14.76 MiB`** | **-51.2%** |
| **Kalu Ganga (`1980×2880`)** | **Execution Time** | `35.547 s` | **`5.856 s`** | **6.1× faster** |
| **Kalu Ganga (`1980×2880`)** | **`tracemalloc` Peak** | `757.15 MiB` | **`250.09 MiB`** | **-507.06 MiB (-67.0%)** |
| **Kalu Ganga (`1980×2880`)** | **Final Memory** | `21.76 MiB` | **`21.75 MiB`** | Output array only |

---

## 4. Regression Tests

- Added `test_d8_flow_accumulation_converging_outlets_nodata_and_no_tolist` in `backend/tests/test_spatial_processor.py` verifying converging flow, disconnected NoData regions, `float32` output, and absence of `.tolist(`.
- Full backend suite (`python -m pytest`): **138 passed**, 0 failed, 0 skipped (126 in `tests --ignore=tests/test_assistant.py` + 12 in `tests/test_assistant.py` with `OLLAMA_TIMEOUT_SECONDS=2`).

---

## 5. Limitations & Remaining Risks

- Docker container memory for the full `TerrainService.refresh_terrain_cache()` pipeline has not yet been re-measured in a rebuilt container (since Docker configuration was not modified in this task).
- Upstream stages (`_load_ascii_grid` ~260–285 MiB spike, `TerrainService` holding all 6 rasters simultaneously, and `condition_dem_priority_flood` redundant `.copy()`) remain candidates for Phase 2 memory optimizations if further reduction below 512 MiB is needed.
