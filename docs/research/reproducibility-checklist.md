# ClimateGuard AI — Baseline Reproducibility Checklist

**Last Verified:** `2026-12-05` (`Asia/Colombo`, `+05:30`)

## Pre-Run Environment & Input Checks
- [x] Python `3.14.7` with `numpy 2.5.3`, `pydantic 2.14.4`, `fastapi 0.165.0`, `sqlite3 3.50.4`.
- [x] `data/weather.db` present (`SHA-256: 98b537e2bc6635a07110479ae89e87746a78c66f3a4ea64b28b206855bb88d29`, `855` past NWP rows `2026-11-23T00:00:00+05:30` to `2026-11-26T22:00:00+05:30`).
- [x] Copernicus DEM GLO-30 cache (`data/geo/dem/kalu_ganga_terrain_summary.json`) present with `hydrology_validated=False`.
- [x] `ProvisionalFloodWeights` and `ProvisionalLandslideWeights` unmodified.

## Execution & Verification Commands
1. Run deterministic baseline evaluation:
   ```bash
   python -m backend.src.models.baseline_evaluation
   ```
2. Run baseline QA test suite:
   ```bash
   cd backend
   python -m pytest tests/test_baseline_evaluation.py -v
   ```
3. Verify `baseline_evaluation_manifest.json` matches `run_baseline_evaluation()` with `0` differences.

## Future Metadata Enhancements (Recommended Non-Urgent)
- [ ] Embed source file SHA-256 hashes (`weather.db`, DEM raster) directly inside `baseline_evaluation_manifest.json`.
- [ ] Embed `baseline_evaluation.py` SHA-256, dependency versions, and wall-clock generation timestamp in `evaluation_metadata`.
- [ ] Embed exact `MIN`/`MAX(observation_timestamp)` from `weather.db` in `dataset_coverage`.
