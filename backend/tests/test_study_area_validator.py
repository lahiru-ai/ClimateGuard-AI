"""
Unit tests for Day 2 StudyAreaValidator:
Geometry validity, CRS, bounding coordinates, geodesic area, and provenance flags.
"""

import json
import tempfile
import unittest
from pathlib import Path

from backend.config import GEO_DIR
from backend.src.gis.study_area_validator import StudyAreaValidator


class TestStudyAreaValidator(unittest.TestCase):
    """Test suite for GeoJSON study area validation."""

    def setUp(self):
        self.validator = StudyAreaValidator()

    def test_validate_kalu_ganga_geojson(self):
        """Validate existing Kalu Ganga approximate AOI GeoJSON."""
        report = self.validator.validate_geojson_file(Path(GEO_DIR) / "kalu_ganga_basin.geojson")
        self.assertTrue(report.is_valid_geometry)
        self.assertEqual(report.geometry_issues, [])
        self.assertFalse(report.is_verified_watershed)
        self.assertGreater(report.area_km2, 2000.0)
        self.assertLess(report.area_km2, 3500.0)
        self.assertEqual(len(report.bounding_box_wgs84), 4)

    def test_detect_self_intersecting_polygon(self):
        """Validator must flag a bowtie self-intersecting polygon as invalid."""
        bowtie_gj = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"is_verified_watershed": False, "source": "Test"},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[
                            [80.0, 6.5],
                            [80.2, 6.7],
                            [80.2, 6.5],
                            [80.0, 6.7],
                            [80.0, 6.5],
                        ]],
                    },
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "bowtie.geojson"
            p.write_text(json.dumps(bowtie_gj), encoding="utf-8")
            report = self.validator.validate_geojson_file(p)
            self.assertFalse(report.is_valid_geometry)
            self.assertGreater(len(report.geometry_issues), 0)

    def test_detect_unclosed_ring(self):
        """Validator must flag an unclosed polygon ring."""
        unclosed_gj = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"is_verified_watershed": False, "source": "Test"},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[
                            [80.0, 6.5],
                            [80.2, 6.5],
                            [80.2, 6.7],
                            [80.0, 6.7],
                        ]],
                    },
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "unclosed.geojson"
            p.write_text(json.dumps(unclosed_gj), encoding="utf-8")
            report = self.validator.validate_geojson_file(p)
            self.assertFalse(report.is_valid_geometry)
            self.assertTrue(any("not closed" in issue for issue in report.geometry_issues))


if __name__ == "__main__":
    unittest.main()
