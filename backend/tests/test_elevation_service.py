"""
Unit tests for Elevation Service, Coordinate Validation, Point-to-Segment Distance, and GeoJSON Integrity.
"""

import json
import unittest
from pathlib import Path

from backend.config import GEO_DIR, KALU_GANGA_BBOX
from backend.src.data.elevation_service import elevation_service


class TestElevationService(unittest.TestCase):
    """Test suite for spatial elevation, coordinate validation, and GeoJSON integrity."""

    def setUp(self):
        self.service = elevation_service

    def test_bounding_box_containment(self):
        """Verify rectangular AOI bounding box correctly classifies coordinates."""
        self.assertTrue(KALU_GANGA_BBOX.contains(6.6828, 80.4034))
        self.assertTrue(KALU_GANGA_BBOX.contains(6.5854, 79.9607))
        self.assertFalse(KALU_GANGA_BBOX.contains(9.6615, 80.0255))
        self.assertFalse(KALU_GANGA_BBOX.contains(7.7102, 81.6924))

    def test_coordinate_validation_rejects_invalid(self):
        """Out-of-range, NaN, and Inf coordinates must raise ValueError."""
        for bad_lat, bad_lon in [
            (91.0, 80.0),
            (-91.0, 80.0),
            (6.7, 181.0),
            (6.7, -181.0),
            (float("nan"), 80.0),
            (6.7, float("inf")),
        ]:
            with self.assertRaises(ValueError):
                self.service.get_topographic_profile(bad_lat, bad_lon)

    def test_topographic_profile_ratnapura(self):
        """Verify topographic proxy profile for Ratnapura reference point."""
        profile = self.service.get_topographic_profile(6.6828, 80.4034)
        self.assertTrue(profile.within_aoi_bbox)
        self.assertTrue(profile.is_synthetic_proxy)
        self.assertEqual(profile.crs, "EPSG:4326")
        self.assertGreaterEqual(profile.elevation_m, 20.0)
        self.assertLessEqual(profile.elevation_m, 80.0)
        self.assertLess(profile.distance_to_kalu_ganga_km, 2.0)

    def test_topographic_profile_kalutara_coast(self):
        """Verify coastal proxy profile for Kalutara outfall."""
        profile = self.service.get_topographic_profile(6.5854, 79.9607)
        self.assertTrue(profile.within_aoi_bbox)
        self.assertLessEqual(profile.elevation_m, 10.0)
        self.assertLessEqual(profile.slope_degrees, 10.0)
        self.assertEqual(profile.slope_class, "Gentle (<10°)")
        self.assertLess(profile.distance_to_kalu_ganga_km, 1.0)

    def test_point_to_segment_river_distance(self):
        """Midpoint between two river stem vertices should have ~0 km distance to segment."""
        # Midpoint between Ratnapura (6.683, 80.403) and Ellagawa (6.740, 80.220)
        mid_lat = (6.683 + 6.740) / 2.0
        mid_lon = (80.403 + 80.220) / 2.0
        dist = self.service.get_distance_to_river_km(mid_lat, mid_lon)
        self.assertLess(dist, 0.2)

    def test_haversine_distance_accuracy(self):
        """Sanity check haversine distance calculation between known coordinates."""
        dist = self.service.haversine_distance_km(6.5854, 79.9607, 6.6828, 80.4034)
        self.assertGreater(dist, 45.0)
        self.assertLess(dist, 55.0)

    def test_geojson_integrity_and_provenance(self):
        """Verify GeoJSON structure, polygon closure, WGS84 lon/lat order, and placeholder labelling."""
        geojson_path = Path(GEO_DIR) / "kalu_ganga_basin.geojson"
        self.assertTrue(geojson_path.exists())

        with open(geojson_path, "r", encoding="utf-8") as f:
            gj = json.load(f)

        self.assertEqual(gj.get("type"), "FeatureCollection")
        features = gj.get("features", [])
        self.assertGreaterEqual(len(features), 2)

        poly_feature = features[0]
        self.assertFalse(poly_feature["properties"].get("is_verified_watershed", True))
        coords = poly_feature["geometry"]["coordinates"][0]
        # Closed linear ring: first == last
        self.assertEqual(coords[0], coords[-1])
        # Verify lon/lat order (Sri Lanka: lon ~79-82, lat ~5-10)
        for lon, lat in coords:
            self.assertGreater(lon, 79.0)
            self.assertLess(lon, 82.0)
            self.assertGreater(lat, 5.0)
            self.assertLess(lat, 10.0)


if __name__ == "__main__":
    unittest.main()
