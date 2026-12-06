"""
Unit tests for Day 2 SpatialTerrainProcessor:
Raster loading, CRS validation, NoData handling, DEM clipping,
Slope (Horn 3x3), Aspect, TWI input requirements, and metadata preservation.
All test rasters are explicitly labelled SYNTHETIC.
"""

import math
import tempfile
import unittest
from pathlib import Path
import numpy as np

from backend.src.gis.spatial_processor import (
    RasterDataset,
    RasterMetadata,
    SpatialTerrainProcessor,
)


class TestSpatialTerrainProcessor(unittest.TestCase):
    """Test suite for GIS raster processing pipeline."""

    def setUp(self):
        self.processor = SpatialTerrainProcessor()

    def _make_synthetic_ramp_dem(
        self,
        width: int = 6,
        height: int = 6,
        cell_size: float = 30.0,
        crs: str = "EPSG:32644",
        nodata: float = -9999.0,
    ) -> RasterDataset:
        """Create a clearly labelled SYNTHETIC planar ramp DEM (elevation increases West->East)."""
        # z(r, c) = 100 + c * 30 * 0.5 -> dz/dx = +0.5 (slopes down toward West, aspect ~ 270 deg)
        cols = np.arange(width, dtype=np.float32)
        arr = np.tile(100.0 + cols * 15.0, (height, 1)).astype(np.float32)
        meta = RasterMetadata(
            crs=crs,
            width=width,
            height=height,
            cell_size_x=cell_size,
            cell_size_y=cell_size,
            origin_x=400000.0,
            origin_y=750000.0,
            nodata=nodata,
            data_source="SYNTHETIC TEST RASTER (Planar Ramp)",
            is_synthetic=True,
        )
        return RasterDataset(data=arr, meta=meta)

    def test_raster_save_and_load_ascii_roundtrip(self):
        """Test saving and loading an ASCII grid preserves dimensions, CRS, NoData, and synthetic flag."""
        dem = self._make_synthetic_ramp_dem()
        dem.data[0, 0] = np.nan  # Inject NoData

        with tempfile.TemporaryDirectory() as tmpdir:
            asc_path = Path(tmpdir) / "synthetic_dem.asc"
            self.processor.save_ascii_grid(dem, asc_path)
            loaded = self.processor.load_dem(asc_path)

            self.assertEqual(loaded.meta.crs, "EPSG:32644")
            self.assertEqual(loaded.meta.width, 6)
            self.assertEqual(loaded.meta.height, 6)
            self.assertTrue(loaded.meta.is_synthetic)
            self.assertTrue(np.isnan(loaded.data[0, 0]))
            self.assertAlmostEqual(float(loaded.data[1, 1]), 115.0, places=3)

    def test_load_dem_rejects_missing_and_unsupported(self):
        """Missing files and unsupported extensions must raise FileNotFoundError / ValueError."""
        with self.assertRaises(FileNotFoundError):
            self.processor.load_dem(Path("non_existent_dem.asc"))

        with tempfile.TemporaryDirectory() as tmpdir:
            bad_file = Path(tmpdir) / "dem.xyz"
            bad_file.write_text("1 2 3")
            with self.assertRaises(ValueError):
                self.processor.load_dem(bad_file)

    def test_crs_and_metadata_validation(self):
        """Empty CRS or non-positive dimensions/cell sizes must raise ValueError."""
        bad_meta = RasterMetadata(
            crs="",
            width=10,
            height=10,
            cell_size_x=30.0,
            cell_size_y=30.0,
            origin_x=0.0,
            origin_y=100.0,
            nodata=-9999.0,
        )
        with self.assertRaises(ValueError):
            self.processor.validate_raster_metadata(bad_meta)

        bad_dims = RasterMetadata(
            crs="EPSG:32644",
            width=0,
            height=10,
            cell_size_x=30.0,
            cell_size_y=30.0,
            origin_x=0.0,
            origin_y=100.0,
            nodata=-9999.0,
        )
        with self.assertRaises(ValueError):
            self.processor.validate_raster_metadata(bad_dims)

    def test_inspect_dem_nodata_handling(self):
        """inspect_dem must accurately count valid vs NoData pixels and compute stats ignoring NaN."""
        dem = self._make_synthetic_ramp_dem(width=4, height=4)
        dem.data[0, 0] = np.nan
        dem.data[3, 3] = np.nan
        report = self.processor.inspect_dem(dem)

        self.assertEqual(report.total_pixels, 16)
        self.assertEqual(report.valid_pixels, 14)
        self.assertEqual(report.nodata_pixels, 2)
        self.assertEqual(report.min_elevation_m, 100.0)
        self.assertEqual(report.max_elevation_m, 145.0)
        self.assertTrue(report.is_synthetic)

    def test_dem_clipping_to_polygon(self):
        """Clipping must crop raster dimensions, update origin, and mask exterior pixels to NaN."""
        dem = self._make_synthetic_ramp_dem(width=10, height=10, cell_size=10.0)
        # Raster covers X: [400000, 400100], Y: [749900, 750000]
        # Clip to inner 40x40m square: X [400020, 400060], Y [749940, 749980]
        poly = [
            (400020.0, 749940.0),
            (400060.0, 749940.0),
            (400060.0, 749980.0),
            (400020.0, 749980.0),
            (400020.0, 749940.0),
        ]
        clipped = self.processor.clip_dem_to_polygon(dem, poly)
        self.assertEqual(clipped.meta.width, 4)
        self.assertEqual(clipped.meta.height, 4)
        self.assertEqual(clipped.data.shape, (4, 4))
        self.assertFalse(np.any(np.isnan(clipped.data)))

        # Non-overlapping polygon must raise ValueError
        disjoint = [
            (500000.0, 800000.0),
            (500100.0, 800000.0),
            (500100.0, 800100.0),
            (500000.0, 800100.0),
            (500000.0, 800000.0),
        ]
        with self.assertRaises(ValueError):
            self.processor.clip_dem_to_polygon(dem, disjoint)

    def test_slope_calculation_degrees(self):
        """Verify Horn 3x3 slope on a known planar ramp (dz/dx = 0.5 -> atan(0.5) ~ 26.565 deg)."""
        dem = self._make_synthetic_ramp_dem(width=5, height=5, cell_size=30.0)
        slope = self.processor.calculate_slope_degrees(dem)

        self.assertEqual(slope.data.shape, (5, 5))
        # Border pixels must be NaN; interior pixels must be atan(0.5) degrees
        self.assertTrue(np.isnan(slope.data[0, 0]))
        expected_deg = math.degrees(math.atan(0.5))
        self.assertAlmostEqual(float(slope.data[2, 2]), expected_deg, places=3)

    def test_aspect_calculation_azimuth(self):
        """Verify aspect azimuths: flat=-1, West-facing=270, South-facing=180."""
        # 1. Flat DEM -> -1.0
        flat_arr = np.full((5, 5), 50.0, dtype=np.float32)
        meta = RasterMetadata("EPSG:32644", 5, 5, 30.0, 30.0, 0.0, 150.0, -9999.0, is_synthetic=True)
        aspect_flat = self.processor.calculate_aspect_degrees(RasterDataset(flat_arr, meta))
        self.assertEqual(float(aspect_flat.data[2, 2]), -1.0)

        # 2. Ramp rising West->East (sloping down West) -> aspect = 270 deg
        ramp_w = self._make_synthetic_ramp_dem(width=5, height=5, cell_size=30.0)
        aspect_w = self.processor.calculate_aspect_degrees(ramp_w)
        self.assertAlmostEqual(float(aspect_w.data[2, 2]), 270.0, places=2)

        # 3. Ramp rising South->North (row 0 is North/highest, row 4 is South/lowest) -> aspect = 180 deg
        rows = np.arange(5, 0, -1, dtype=np.float32).reshape(5, 1)
        arr_s = np.tile(rows * 10.0, (1, 5))
        aspect_s = self.processor.calculate_aspect_degrees(RasterDataset(arr_s, meta))
        self.assertAlmostEqual(float(aspect_s.data[2, 2]), 180.0, places=2)

    def test_twi_input_requirements_and_calculation(self):
        """TWI must reject missing/invalid flow accumulation and compute ln(a / tan(beta)) when valid."""
        dem = self._make_synthetic_ramp_dem(width=5, height=5, cell_size=30.0)
        slope = self.processor.calculate_slope_degrees(dem)

        # Missing flow accumulation
        with self.assertRaises(ValueError):
            self.processor.calculate_twi(slope, None)  # type: ignore

        # Shape mismatch
        with self.assertRaises(ValueError):
            self.processor.calculate_twi(slope, np.ones((3, 3), dtype=np.float32))

        # Non-positive flow accumulation
        bad_fa = np.ones((5, 5), dtype=np.float32)
        bad_fa[2, 2] = 0.0
        with self.assertRaises(ValueError):
            self.processor.calculate_twi(slope, bad_fa)

        # Valid TWI: flow_accumulation = 10 cells, cell_size = 30m -> a = 300 m²/m, tan(beta) = 0.5
        valid_fa = np.full((5, 5), 10.0, dtype=np.float32)
        twi = self.processor.calculate_twi(slope, valid_fa)
        expected_twi = math.log(300.0 / 0.5)
        self.assertAlmostEqual(float(twi.data[2, 2]), expected_twi, places=3)

    def test_d8_flow_accumulation_converging_outlets_nodata_and_no_tolist(self):
        """Verify D8 flow accumulation on converging, multi-outlet, NoData, and disconnected DEMs without .tolist()."""
        import inspect

        # 1. Converging V-valley draining to bottom-center outlet (25 cells total)
        v_arr = np.array([
            [10, 9, 8, 9, 10],
            [9,  8, 7, 8,  9],
            [8,  7, 6, 7,  8],
            [7,  6, 5, 6,  7],
            [6,  5, 4, 5,  6],
        ], dtype=np.float32)
        meta_5 = RasterMetadata("EPSG:32644", 5, 5, 30.0, 30.0, 0.0, 150.0, -9999.0, is_synthetic=True)
        fa_v = self.processor.calculate_flow_accumulation(RasterDataset(v_arr, meta_5))
        self.assertEqual(fa_v.data.dtype, np.float32)
        self.assertEqual(fa_v.data.shape, (5, 5))
        self.assertEqual(float(fa_v.data[4, 2]), 25.0)

        # 2. Disconnected regions separated by NoData column
        disc_arr = np.array([
            [10, 9, np.nan, 20, 19],
            [ 8, 7, np.nan, 18, 17],
        ], dtype=np.float32)
        meta_disc = RasterMetadata("EPSG:32644", 5, 2, 30.0, 30.0, 0.0, 60.0, -9999.0, is_synthetic=True)
        fa_disc = self.processor.calculate_flow_accumulation(RasterDataset(disc_arr, meta_disc))
        self.assertTrue(np.all(np.isnan(fa_disc.data[:, 2])))
        self.assertEqual(float(fa_disc.data[1, 1]), 4.0)
        self.assertEqual(float(fa_disc.data[1, 4]), 4.0)

        # 3. Ensure .tolist() is not used in calculate_flow_accumulation
        src = inspect.getsource(self.processor.calculate_flow_accumulation)
        self.assertNotIn(".tolist(", src)

    def test_ascii_grid_loader_streaming_validation_and_edge_cases(self):
        """Verify streaming ASCII loader handles negative values, NoData, and rejects malformed files."""
        import inspect

        with tempfile.TemporaryDirectory() as tmpdir:
            tdir = Path(tmpdir)
            valid_p = tdir / "valid.asc"
            valid_p.write_text(
                "ncols 3\nnrows 2\nxllcorner 79.9\nyllcorner 6.4\ncellsize 0.01\nnodata_value -9999\n"
                "-5.5 -9999 12.25\n0.0 100.5 -1.25\n",
                encoding="utf-8",
            )
            ds = self.processor.load_dem(valid_p, crs_override="EPSG:4326")
            self.assertEqual(ds.data.shape, (2, 3))
            self.assertEqual(ds.data.dtype, np.float32)
            self.assertTrue(np.isnan(ds.data[0, 1]))
            self.assertAlmostEqual(float(ds.data[0, 0]), -5.5, places=4)
            self.assertAlmostEqual(float(ds.data[1, 2]), -1.25, places=4)

            bad_cases = [
                "ncols 2\nnrows 2\n1 2\n",
                "ncols 2\nnrows 2\ncellsize 10\n1 2\n3 4\n",
                "ncols 3\nnrows 2\nxllcorner 0\nyllcorner 0\ncellsize 1\nnodata_value -9999\n1 2 3\n4 5\n",
                "ncols 2\nnrows 2\nxllcorner 0\nyllcorner 0\ncellsize 1\nnodata_value -9999\n1 2\n3 4 5\n",
                "ncols 2\nnrows 2\nxllcorner 0\nyllcorner 0\ncellsize 1\nnodata_value -9999\n1 2\n",
                "ncols 2\nnrows 2\nxllcorner 0\nyllcorner 0\ncellsize 1\nnodata_value -9999\n1 abc\n3 4\n",
            ]
            for i, content in enumerate(bad_cases):
                bp = tdir / f"bad_{i}.asc"
                bp.write_text(content, encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.processor.load_dem(bp, crs_override="EPSG:4326")

        src_load = inspect.getsource(self.processor._load_ascii_grid)
        self.assertIn("np.fromstring", src_load)


if __name__ == "__main__":
    unittest.main()
