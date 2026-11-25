"""
Unit tests for Elevation and Topographic Service.
"""

import unittest
from backend.src.data.elevation_service import ElevationService, elevation_service
from backend.config import KALU_GANGA_BBOX


class TestElevationService(unittest.TestCase):
    """Test suite for spatial elevation and river distance calculations."""

    def setUp(self):
        self.service = elevation_service

    def test_bounding_box_containment(self):
        """Verify spatial bounding box correctly classifies Kalu Ganga points."""
        # Inside Kalu Ganga basin: Ratnapura Town (6.6828, 80.4034)
        self.assertTrue(KALU_GANGA_BBOX.contains(6.6828, 80.4034))
        # Inside Kalu Ganga basin: Kalutara Estuary (6.5854, 79.9607)
        self.assertTrue(KALU_GANGA_BBOX.contains(6.5854, 79.9607))
        # Outside Kalu Ganga basin: Jaffna (9.6615, 80.0255)
        self.assertFalse(KALU_GANGA_BBOX.contains(9.6615, 80.0255))
        # Outside Kalu Ganga basin: Batticaloa (7.7102, 81.6924)
        self.assertFalse(KALU_GANGA_BBOX.contains(7.7102, 81.6924))

    def test_topographic_profile_ratnapura(self):
        """Verify topographic profile for Ratnapura town."""
        profile = self.service.get_topographic_profile(6.6828, 80.4034)
        self.assertTrue(profile.within_basin_boundary)
        self.assertGreaterEqual(profile.elevation_m, 20.0)
        self.assertLessEqual(profile.elevation_m, 80.0)
        # Should be very close to the river stem (< 2 km)
        self.assertLess(profile.distance_to_kalu_ganga_km, 2.0)
        self.assertIn(profile.slope_class, ["Gentle (<10°)", "Moderate (10°-25°)", "Steep (25°-35°)"])

    def test_topographic_profile_kalutara_coast(self):
        """Verify coastal profile for Kalutara outfall."""
        profile = self.service.get_topographic_profile(6.5854, 79.9607)
        self.assertTrue(profile.within_basin_boundary)
        self.assertLessEqual(profile.elevation_m, 10.0)
        self.assertLessEqual(profile.slope_degrees, 10.0)
        self.assertEqual(profile.slope_class, "Gentle (<10°)")
        self.assertLess(profile.distance_to_kalu_ganga_km, 1.0)

    def test_haversine_distance_accuracy(self):
        """Sanity check haversine distance calculation between known coordinates."""
        # Distance between Kalutara (6.5854, 79.9607) and Ratnapura (6.6828, 80.4034) ~ 50 km
        dist = self.service.haversine_distance_km(6.5854, 79.9607, 6.6828, 80.4034)
        self.assertGreater(dist, 45.0)
        self.assertLess(dist, 55.0)


if __name__ == "__main__":
    unittest.main()
