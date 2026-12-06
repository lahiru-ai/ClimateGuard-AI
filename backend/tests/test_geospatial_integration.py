"""
Geospatial Data Integration & Terrain Intelligence Tests
Covers:
- GeoTIFF / ASCII Grid validation, CRS handling, raster clipping, NoData handling
- Point elevation extraction, Horn (1981) slope & aspect, D8 flow direction & accumulation, TWI
- 9-station coordinate coverage validation
- TerrainService missing-DEM behavior vs. DEM-derived feature extraction
- Synthetic raster rejection in operational mode
- Flood & Landslide AssessmentService integration + uncertainty reporting
- GIS Terrain API endpoints (/api/v1/gis/terrain, /api/v1/gis/terrain/{station_id})
"""

from datetime import datetime, timedelta
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

from backend.config import KEY_MONITORING_STATIONS
from backend.src.data.open_meteo_collector import COLOMBO_TZ, OpenMeteoCollector
from backend.src.data.weather_repository import SQLiteWeatherRepository
from backend.src.gis.spatial_processor import (
    RasterDataset,
    RasterMetadata,
    SpatialTerrainProcessor,
)
from backend.src.gis.terrain_service import TerrainService
from backend.src.services.assessment_service import AssessmentService
from backend.src.services.weather_service import WeatherService
from backend.tests.test_api_v1 import _asgi_request
from backend.tests.test_weather_integration import _build_mock_open_meteo_payload


class TestGeospatialIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.proc = SpatialTerrainProcessor()

        # Build a small 10x10 EPSG:4326 test grid covering Kalu Ganga bbox [79.90..80.70, 6.40..6.95]
        # Sloping downward from East (80.70) toward West (79.90)
        rows, cols = 10, 10
        cell = 0.09  # covers 79.85..80.75 (x) and 6.10..7.00 (y)
        data = np.zeros((rows, cols), dtype=np.float32)
        for r in range(rows):
            for c in range(cols):
                data[r, c] = 50.0 + c * 25.0 + (rows - 1 - r) * 5.0
        # Inject one NoData pixel at (row=0, col=0)
        data[0, 0] = np.nan

        self.meta = RasterMetadata(
            crs="EPSG:4326",
            width=cols,
            height=rows,
            cell_size_x=cell,
            cell_size_y=cell,
            origin_x=79.85,
            origin_y=7.00,
            nodata=-9999.0,
            data_source="TEST_GRID_FIXTURE",
            is_synthetic=False,
        )
        self.dem = RasterDataset(data=data, meta=self.meta)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_geotiff_validation_and_missing_file_handling(self):
        missing_tif = Path(self.tmp_dir.name) / "missing.tif"
        with self.assertRaises(FileNotFoundError):
            self.proc.load_dem(missing_tif)

        # Existing .tif without rasterio raises clear RuntimeError (or loads if rasterio installed)
        fake_tif = Path(self.tmp_dir.name) / "dummy.tif"
        fake_tif.write_bytes(b"not-a-geotiff")
        with self.assertRaises((RuntimeError, Exception)):
            self.proc.load_dem(fake_tif)

    def test_crs_reprojection_handling(self):
        same = self.proc.reproject_dataset(self.dem, "EPSG:4326")
        self.assertEqual(same.meta.crs, "EPSG:4326")
        np.testing.assert_allclose(same.data, self.dem.data, equal_nan=True)

        with self.assertRaises(RuntimeError):
            self.proc.reproject_dataset(self.dem, "EPSG:32644")

    def test_raster_clipping_and_nodata_preservation(self):
        ring = [
            (79.90, 6.40),
            (80.70, 6.40),
            (80.70, 6.95),
            (79.90, 6.95),
            (79.90, 6.40),
        ]
        clipped = self.proc.clip_dem_to_polygon(self.dem, ring)
        self.assertGreater(clipped.meta.width, 0)
        self.assertGreater(clipped.meta.height, 0)
        # NoData at top-left remains NaN, never 0.0
        self.assertTrue(np.isnan(clipped.data[0, 0]))

    def test_elevation_extraction_and_out_of_bounds(self):
        # Ratnapura (80.4034, 6.6828) is inside bounds
        val = self.proc.extract_value_at_coordinate(self.dem, 80.4034, 6.6828)
        self.assertIsNotNone(val)
        self.assertGreater(val, 0.0)

        # Out of bounds returns None
        self.assertIsNone(self.proc.extract_value_at_coordinate(self.dem, 75.0, 6.68))

        # NoData pixel at (79.86, 6.99) returns None, never 0.0
        self.assertIsNone(self.proc.extract_value_at_coordinate(self.dem, 79.86, 6.99))

    def test_slope_aspect_d8_flow_accumulation_and_twi(self):
        slope = self.proc.calculate_slope_degrees(self.dem)
        aspect = self.proc.calculate_aspect_degrees(self.dem)
        fdir = self.proc.calculate_d8_flow_direction(self.dem)
        facc = self.proc.calculate_flow_accumulation(self.dem)

        # NoData pixel propagates NaN in flow direction and accumulation
        self.assertTrue(np.isnan(fdir.data[0, 0]))
        self.assertTrue(np.isnan(facc.data[0, 0]))

        # Valid interior cells have flow accumulation >= 1 and downstream > upstream
        valid_acc = facc.data[~np.isnan(facc.data)]
        self.assertTrue(np.all(valid_acc >= 1.0))
        self.assertGreater(float(np.nanmax(facc.data)), 1.0)

        twi = self.proc.calculate_twi(slope, facc.data)
        # Interior pixel (row=5, col=5) should have finite slope, aspect, and TWI
        self.assertFalse(np.isnan(slope.data[5, 5]))
        self.assertFalse(np.isnan(aspect.data[5, 5]))
        self.assertFalse(np.isnan(twi.data[5, 5]))

        # TWI rejects zero or negative flow accumulation
        bad_fa = np.ones_like(slope.data)
        bad_fa[3, 3] = 0.0
        with self.assertRaises(ValueError):
            self.proc.calculate_twi(slope, bad_fa)

    def test_station_coordinate_coverage_across_all_nine_stations(self):
        cov = self.proc.validate_station_coverage(self.dem, KEY_MONITORING_STATIONS)
        self.assertEqual(cov["total_stations"], 9)
        self.assertEqual(cov["stations_inside_bounds"], 9)
        self.assertEqual(cov["stations_with_valid_pixel"], 9)
        self.assertTrue(all(not s["is_verified_physical_gauge"] for s in cov["station_checks"]))

    def test_terrain_service_missing_dem_and_synthetic_rejection(self):
        empty_dem_dir = Path(self.tmp_dir.name) / "empty_dem"
        empty_dem_dir.mkdir()
        ts = TerrainService(dem_dir=empty_dem_dir)
        summary = ts.get_terrain_summary()
        self.assertFalse(summary["dem_available"])
        self.assertEqual(summary["terrain_data_quality"], "UNAVAILABLE")
        self.assertEqual(len(summary["stations"]), 9)
        self.assertTrue(all(s["elevation_m"] is None for s in summary["stations"]))

        # Synthetic DEM file must be rejected in operational mode
        synth_dir = Path(self.tmp_dir.name) / "synth_dem"
        synth_dir.mkdir()
        synth_meta = RasterMetadata(**{**self.meta.__dict__, "is_synthetic": True})
        self.proc.save_ascii_grid(RasterDataset(data=self.dem.data, meta=synth_meta), synth_dir / "synth.asc")
        ts_synth = TerrainService(dem_dir=synth_dir)
        s_synth = ts_synth.get_terrain_summary()
        self.assertFalse(s_synth["dem_available"])
        self.assertEqual(s_synth["terrain_data_quality"], "UNAVAILABLE")

    def test_assessment_integration_and_uncertainty_with_and_without_dem(self):
        repo = SQLiteWeatherRepository(db_path=Path(self.tmp_dir.name) / "w.db")
        collector = OpenMeteoCollector(cache_dir=Path(self.tmp_dir.name) / "raw", timeout_seconds=5.0)
        ws = WeatherService(repository=repo, collector=collector)
        ref_hour = datetime.now(COLOMBO_TZ).replace(minute=0, second=0, microsecond=0)
        payload = _build_mock_open_meteo_payload(ref_hour, past_hours=75, forecast_hours=4, rain_per_hour=2.5)
        with patch.object(collector, "fetch_raw_payload", return_value=(payload, json.dumps(payload).encode("utf-8"))):
            ws.collect_station("KG-RAT", reference_time=ref_hour)

        # 1. Without DEM: terrain features remain missing, uncertainty reports unverified terrain
        empty_dem_dir = Path(self.tmp_dir.name) / "no_dem"
        empty_dem_dir.mkdir()
        svc_no_dem = AssessmentService(weather_service=ws, terrain_service=TerrainService(dem_dir=empty_dem_dir))
        flood_no = svc_no_dem.assess_flood_automatic("KG-RAT", reference_time=ref_hour)
        land_no = svc_no_dem.assess_landslide_automatic("KG-RAT", reference_time=ref_hour)
        self.assertFalse(flood_no["terrain_metadata"]["dem_available"])
        self.assertIn("slope_degrees", land_no["missing_features"])
        self.assertTrue(land_no["uncertainty_report"]["unverified_terrain_information"])

        # 2. With valid non-synthetic ASCII DEM fixture: terrain features populate
        dem_dir = Path(self.tmp_dir.name) / "with_dem"
        dem_dir.mkdir()
        self.proc.save_ascii_grid(self.dem, dem_dir / "kalu_ganga_test.asc")
        svc_with_dem = AssessmentService(weather_service=ws, terrain_service=TerrainService(dem_dir=dem_dir))
        flood_ok = svc_with_dem.assess_flood_automatic("KG-RAT", reference_time=ref_hour)
        land_ok = svc_with_dem.assess_landslide_automatic("KG-RAT", reference_time=ref_hour)
        self.assertTrue(flood_ok["terrain_metadata"]["dem_available"])
        self.assertFalse(flood_ok["terrain_metadata"]["hydrology_validated"])
        self.assertIn(
            "flow_accumulation_cells (unvalidated D8 hydrology)",
            flood_ok["excluded_unvalidated_indicators"],
        )
        self.assertIn("twi (unvalidated D8 hydrology)", land_ok["excluded_unvalidated_indicators"])
        self.assertNotIn("slope_degrees", land_ok["missing_features"])
        self.assertIn("elevation_m", land_ok["available_features"])
        self.assertIn("slope_degrees", land_ok["available_features"])
        self.assertNotIn("twi", land_ok["available_features"])
        self.assertFalse(land_ok["uncertainty_report"]["unverified_terrain_information"])

    def test_gis_terrain_api_endpoints(self):
        from backend.src.api.v1 import routes as api_routes
        orig_ts = api_routes._service.terrain_service
        dem_dir = Path(self.tmp_dir.name) / "api_dem"
        dem_dir.mkdir()
        self.proc.save_ascii_grid(self.dem, dem_dir / "kalu_ganga_test.asc")
        api_routes._service.terrain_service = TerrainService(dem_dir=dem_dir)
        try:
            st_sum, _, body_sum = _asgi_request("GET", "/api/v1/gis/terrain")
            self.assertEqual(st_sum, 200)
            data_sum = json.loads(body_sum.decode("utf-8"))
            self.assertTrue(data_sum["dem_available"])
            self.assertEqual(len(data_sum["stations"]), 9)

            st_one, _, _ = _asgi_request("GET", "/api/v1/gis/terrain/KG-RAT")
            self.assertEqual(st_one, 200)

            st_404, _, _ = _asgi_request("GET", "/api/v1/gis/terrain/NON_EXISTENT")
            self.assertEqual(st_404, 404)
        finally:
            api_routes._service.terrain_service = orig_ts

    def test_hand_calculated_valley_flow_accumulation_and_priority_flood_sinks(self):
        # 5x5 V-shaped valley sloping toward bottom-center outlet (row=4, col=2)
        # with an interior depression at (2, 2) and a flat plateau at row=1
        valley = np.array([
            [30.0, 25.0, 20.0, 25.0, 30.0],
            [28.0, 22.0, 18.0, 22.0, 28.0],
            [26.0, 20.0, 10.0, 20.0, 26.0],  # 10.0 is a deep pit!
            [24.0, 18.0, 14.0, 18.0, 24.0],
            [22.0, 16.0, 12.0, 16.0, 22.0],
        ], dtype=np.float32)
        meta = RasterMetadata(
            crs="EPSG:32644",
            width=5,
            height=5,
            cell_size_x=30.0,
            cell_size_y=30.0,
            origin_x=400000.0,
            origin_y=740000.0,
            nodata=-9999.0,
            data_source="TEST_SYNTHETIC_VALLEY",
            is_synthetic=True,
        )
        ds = RasterDataset(data=valley, meta=meta)

        # Unconditioned: pit at (2,2) traps flow (fdir == 0)
        fdir_raw = self.proc.calculate_d8_flow_direction(ds)
        self.assertEqual(fdir_raw.data[2, 2], 0.0)

        # Priority-Flood conditioned: pit filled above 14.0, zero interior sinks
        cond = self.proc.condition_dem_priority_flood(ds, epsilon=1e-4)
        self.assertTrue(cond.meta.is_hydrologically_conditioned)
        self.assertGreater(cond.data[2, 2], 14.0)
        fdir_cond = self.proc.calculate_d8_flow_direction(cond)
        self.assertNotEqual(fdir_cond.data[2, 2], 0.0)

        # Flow accumulation propagates through filled pit to downstream cells
        facc = self.proc.calculate_flow_accumulation(cond)
        self.assertTrue(facc.meta.is_hydrologically_conditioned)
        self.assertGreater(facc.data[4, 2], facc.data[2, 2])

    def test_flat_area_resolution_and_twi_nan_propagation(self):
        # 5x5 flat interior surrounded by lower border at (4, 2)
        flat = np.full((5, 5), 50.0, dtype=np.float32)
        flat[4, 2] = 40.0
        flat[0, 0] = np.nan  # NoData corner
        meta = RasterMetadata(
            crs="EPSG:32644",
            width=5,
            height=5,
            cell_size_x=30.0,
            cell_size_y=30.0,
            origin_x=400000.0,
            origin_y=740000.0,
            nodata=-9999.0,
            data_source="TEST_SYNTHETIC_FLAT",
            is_synthetic=True,
        )
        ds = RasterDataset(data=flat, meta=meta)
        cond = self.proc.condition_dem_priority_flood(ds, epsilon=1e-4)
        self.assertTrue(np.isnan(cond.data[0, 0]))

        facc = self.proc.calculate_flow_accumulation(cond)
        self.assertTrue(np.isnan(facc.data[0, 0]))
        # Outlet (4, 2) receives flow from interior flat cells
        self.assertGreater(facc.data[4, 2], 1.0)

        slope = self.proc.calculate_slope_degrees(ds)
        twi = self.proc.calculate_twi(slope, facc.data)
        self.assertTrue(np.isnan(twi.data[0, 0]))
        self.assertTrue(np.isnan(twi.data[4, 2]))  # border slope is NaN -> TWI NaN

    def test_terrain_cache_invalidation_and_granular_quality_labels(self):
        dem_dir = Path(self.tmp_dir.name) / "cache_dem"
        dem_dir.mkdir()
        asc_path = dem_dir / "kalu_ganga_test.asc"
        self.proc.save_ascii_grid(self.dem, asc_path)

        ts = TerrainService(dem_dir=dem_dir)
        s1 = ts.refresh_terrain_cache()
        self.assertEqual(s1["source_dataset_status"], "SOURCE_VERIFIED")
        self.assertEqual(s1["raster_processing_status"], "COMPLETED")
        self.assertEqual(s1["hydrological_derivatives_status"], "CONDITIONED_PRIORITY_FLOOD_UNVALIDATED_ROUTING")
        self.assertEqual(s1["research_suitability_status"], "RESEARCH_PROTOTYPE_NOT_VALIDATED")
        self.assertNotEqual(s1["terrain_data_quality"], "DEM_VERIFIED")
        self.assertTrue(s1["hydrologically_conditioned"])

        cache_file = dem_dir / "kalu_ganga_terrain_summary.json"
        self.assertTrue(cache_file.exists())
        self.assertIn("cache_dem_sha256", s1)
        ts_1 = s1["processing_timestamp"]

        # Changing mtime alone (e.g., Docker COPY) must NOT invalidate SHA-256-validated cache
        import os as _os
        _os.utime(asc_path, (1700000000, 1700000000))
        ts_mtime = TerrainService(dem_dir=dem_dir)
        s_mtime = ts_mtime.refresh_terrain_cache()
        self.assertEqual(s_mtime["processing_timestamp"], ts_1)

        # Modify DEM content/size -> cache must invalidate and recompute
        with open(asc_path, "a", encoding="utf-8") as f:
            f.write("\n")
        ts2 = TerrainService(dem_dir=dem_dir)
        s2 = ts2.refresh_terrain_cache()
        self.assertNotEqual(s2["processing_timestamp"], ts_1)

    def test_missing_weather_still_returns_insufficient_data_with_dem_present(self):
        dem_dir = Path(self.tmp_dir.name) / "dem_only"
        dem_dir.mkdir()
        self.proc.save_ascii_grid(self.dem, dem_dir / "kalu_ganga_test.asc")

        repo = SQLiteWeatherRepository(db_path=Path(self.tmp_dir.name) / "empty_w.db")
        collector = OpenMeteoCollector(cache_dir=Path(self.tmp_dir.name) / "raw", timeout_seconds=5.0)
        ws = WeatherService(repository=repo, collector=collector)
        svc = AssessmentService(weather_service=ws, terrain_service=TerrainService(dem_dir=dem_dir))

        flood = svc.assess_flood_automatic("KG-RAT")
        landslide = svc.assess_landslide_automatic("KG-RAT")
        self.assertEqual(flood["risk_category"], "Insufficient Data")
        self.assertEqual(landslide["risk_category"], "Insufficient Data")
