# ClimateGuard AI: WorldCover Planetary Computer Controlled Acquisition Report

**Generated at:** 2026-12-06T00:07+05:30  
**PC Acquisition Manifest:** [`data/manifests/worldcover-planetary-computer-acquisition.json`](../../data/manifests/worldcover-planetary-computer-acquisition.json)  
**WorldCover Manifest:** [`data/manifests/national-worldcover-acquisition-manifest.json`](../../data/manifests/national-worldcover-acquisition-manifest.json)  
**Central Registry:** [`data/manifests/national-dataset-acquisition-registry.json`](../../data/manifests/national-dataset-acquisition-registry.json)

## 1. Executive Summary

Executed controlled HTTP Range (`128 KB`, `HTTP 206`) acquisition of `N03E078`, `N06E081`, and `N09E078` from **Microsoft Planetary Computer** (`esa-worldcover` STAC + fresh anonymous SAS token) using [acquire_worldcover_planetary_computer.py](../../backend/scripts/acquire_worldcover_planetary_computer.py), writing exclusively to separate `*.pc.tif.part` files.

- All 4 pre-existing AWS-origin files (`N06E078` complete `34,407,738` B + 3 AWS `.tif.part` files) were verified **100% untouched**.
- Planetary Computer achieved **`13.25–19.46 KB/s`** sustained average throughput with zero connection resets, stopping cleanly at the `120s` per-tile budget (`STOPPED_TIME_BUDGET`) with all 3 `*.pc.tif.part` files checkpointed and SHA-256 hashed.
- No tile was marked `COMPLETE` (none finished within `120s`), and no national mosaic was created.

---

## 2. Planetary Computer Tile Progress (`*.pc.tif.part`)

| Tile | Status | Bytes Downloaded | Expected Bytes | % Complete | Avg Speed | Partial SHA-256 |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `N03E078` | `STOPPED_TIME_BUDGET` | `655,360` | `2,233,905` | `29.34%` | `13.25 KB/s` | `e0256abc8eadcc9fde8e98e6134cc6488e0f012b5b6e1534e44c3b2e24704e75` |
| `N06E081` | `STOPPED_TIME_BUDGET` | `786,432` | `19,310,758` | `4.07%` | `13.76 KB/s` | `5085a03f63c66700a33156a2b6ca9c6d5cfdde214156f612bb0657f1dd4939ad` |
| `N09E078` | `STOPPED_TIME_BUDGET` | `1,572,864` | `92,254,923` | `1.70%` | `19.46 KB/s` | `5604cd7784625c6a99f1f7274b00d3713e7bb3bcb260345eaf9704a0c6ff18a1` |

**Total downloaded from Planetary Computer in this run:** `3,014,656` bytes (`2.88 MB` across `120s` per-tile controlled budget).

---

## 3. Preserved AWS-Origin Files (Untouched)

- `data/raw/worldcover_2021/ESA_WorldCover_10m_2021_v200_N06E078_Map.tif` — `34,407,738` bytes (`COMPLETE`, `61.107%` Sri Lanka ADM0)
- `data/raw/worldcover_2021/ESA_WorldCover_10m_2021_v200_N03E078_Map.tif.part` — `208,468` bytes
- `data/raw/worldcover_2021/ESA_WorldCover_10m_2021_v200_N06E081_Map.tif.part` — `65,536` bytes
- `data/raw/worldcover_2021/ESA_WorldCover_10m_2021_v200_N09E078_Map.tif.part` — `131,072` bytes

---

## 4. Next Steps (When Bandwidth Permits)

At the observed `13–19 KB/s` link speed, completing the remaining `110.8 MB` across `N03E078` (`~2 min`), `N06E081` (`~23 min`), and `N09E078` (`~80 min`) requires ~105 minutes on the current link or a faster connection. Re-running:
```powershell
$env:PYTHONPATH="."
python backend/scripts/acquire_worldcover_planetary_computer.py --max-seconds 1800
```
will automatically obtain a fresh SAS token and resume all three `*.pc.tif.part` files from their exact byte offsets.
