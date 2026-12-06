"""
River Network & Watershed Intelligence Tests
Covers:
- Missing river/watershed data behavior (returns UNAVAILABLE / unverified AOI, never schematic fallback)
- WGS84 (EPSG:4326) -> UTM Zone 44N (EPSG:32644) projection accuracy
- Geometry validation, consecutive-duplicate repair, and invalid geometry rejection
- Projected river proximity calculations across all 9 reference locations
- Synthetic river fixture rejection in operational mode
- AOI vs. verified watershed distinction & provenance preservation
- /api/v1/gis/rivers and /api/v1/gis/watershed API endpoints
"""

import json
import math
from pathlib import Path
import tempfile
import unittest

from backend.config import KEY_MONITORING_STATIONS
from backend.src.gis.river_watershed_service import (
    RiverWatershedService,
    wgs84_to_utm44n,
)
from backend.tests.test_api_v1 import _asgi_request


class TestRiverWatershedIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.rivers_dir = Path(self.tmp_dir.name) / "rivers"
        self.watersheds_dir = Path(self.tmp_dir.name) / "watersheds"
        self.rivers_dir.mkdir()
        self.watersheds_dir.mkdir()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_missing_river_and_watershed_retain_unverified_status(self):
        svc = RiverWatershedService(
            rivers_dir=self.rivers_dir,
            watersheds_dir=self.watersheds_dir,
        )
        ws = svc.get_watershed_status()
        self.assertFalse(ws["watershed_boundary_verified"])
        self.assertIn("kalu_ganga_basin.geojson", ws["file_name"])

        rn = svc.get_river_network_summary()
        self.assertFalse(rn["river_network_available"])
        self.assertEqual(rn["processing_status"], "UNAVAILABLE")
        self.assertEqual(rn["feature_count"], 0)
        self.assertEqual(len(rn["stations"]), 9)
        self.assertTrue(all(s["nearest_river_distance_m"] is None for s in rn["stations"]))
        self.assertTrue(all(not s["is_verified_physical_gauge"] for s in rn["stations"]))

    def test_utm44n_projection_accuracy_for_sri_lanka(self):
        # Ratnapura (80.4034 E, 6.6828 N) -> Easting ~434 km, Northing ~738 km in UTM Zone 44N
        e1, n1 = wgs84_to_utm44n(80.4034, 6.6828)
        e2, n2 = wgs84_to_utm44n(80.4034, 6.6928)  # +0.01 deg lat (~1.106 km)
        self.assertGreater(e1, 400000.0)
        self.assertLess(e1, 500000.0)
        self.assertGreater(n1, 700000.0)
        dist_m = math.hypot(e2 - e1, n2 - n1)
        self.assertAlmostEqual(dist_m, 1105.8, delta=5.0)

    def test_geometry_validation_repair_proximity_and_synthetic_rejection(self):
        # Create an explicit synthetic test river fixture
        fc = {
            "type": "FeatureCollection",
            "metadata": {
                "source": "TEST_SYNTHETIC_RIVER_FIXTURE",
                "is_official_government_data": False,
                "is_synthetic": True,
            },
            "features": [
                {
                    "type": "Feature",
                    "properties": {"source_id": "RIV-1", "name": "Test Main Stem"},
                    "geometry": {
                        "type": "LineString",
                        # Duplicate vertex in middle should be repaired; valid overlap with AOI
                        "coordinates": [
                            [80.4034, 6.6828],
                            [80.4034, 6.6828],
                            [80.2200, 6.7400],
                            [79.9607, 6.5854],
                        ],
                    },
                },
                {
                    "type": "Feature",
                    "properties": {"source_id": "RIV-BAD", "name": "Invalid Single Point"},
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [[80.4, 6.68]],
                    },
                },
            ],
        }
        (self.rivers_dir / "test_rivers.geojson").write_text(json.dumps(fc), encoding="utf-8")

        svc = RiverWatershedService(rivers_dir=self.rivers_dir, watersheds_dir=self.watersheds_dir)
        # Operational mode rejects synthetic river files
        with self.assertRaises(ValueError):
            svc.get_river_network_summary(allow_synthetic_for_testing=False)

        # Testing mode validates, repairs duplicate vertex, rejects invalid geometry, and computes UTM 44N distances
        summary = svc.get_river_network_summary(allow_synthetic_for_testing=True)
        self.assertTrue(summary["river_network_available"])
        self.assertEqual(summary["projected_crs"], "EPSG:32644")
        self.assertEqual(summary["feature_count"], 1)
        self.assertEqual(summary["repaired_duplicate_vertices"], 1)
        self.assertEqual(summary["rejected_geometries"], 1)
        self.assertFalse(summary["is_official_government_data"])

        rat = next(s for s in summary["stations"] if s["station_id"] == "KG-RAT")
        self.assertAlmostEqual(rat["nearest_river_distance_m"], 0.0, places=1)
        self.assertEqual(rat["nearest_river_id"], "RIV-1")

    def test_gis_rivers_and_watershed_api_endpoints(self):
        st_riv, _, body_riv = _asgi_request("GET", "/api/v1/gis/rivers")
        self.assertEqual(st_riv, 200)
        d_riv = json.loads(body_riv.decode("utf-8"))
        self.assertTrue(d_riv["river_network_available"])
        self.assertTrue(d_riv["candidate_river_available"])
        self.assertFalse(d_riv["verified_river_available"])
        self.assertFalse(d_riv["is_verified_river_geometry"])
        self.assertFalse(d_riv["is_official_government_data"])
        self.assertEqual(d_riv["river_provenance"], "hydrosheds_candidate")
        self.assertEqual(d_riv["source_resolution"], "approximately 500m")
        self.assertEqual(d_riv["verified_geojson"]["features"], [])
        self.assertGreater(len(d_riv["candidate_geojson"]["features"]), 0)
        first_feat = d_riv["candidate_geojson"]["features"][0]
        self.assertIn("HYRIV_ID", first_feat["properties"])
        self.assertIsNone(first_feat["properties"]["name"])
        self.assertEqual(len(d_riv["stations"]), 9)
        self.assertTrue(all(s["verification_status"] == "hydrosheds_candidate_unverified" for s in d_riv["stations"]))

        st_ws, _, body_ws = _asgi_request("GET", "/api/v1/gis/watershed")
        self.assertEqual(st_ws, 200)
        d_ws = json.loads(body_ws.decode("utf-8"))
        self.assertFalse(d_ws["watershed_boundary_verified"])
        self.assertTrue(d_ws["candidate_watershed_available"])
        cand = d_ws["candidate_watershed"]
        self.assertEqual(cand["data_provenance"], "hydrosheds_candidate")
        self.assertEqual(cand["sub_basin_count"], 9)
        self.assertAlmostEqual(cand["total_sub_area_km2"], 2942.4, places=1)
        self.assertFalse(cand["is_official_government_data"])
        self.assertFalse(cand["is_verified_watershed"])
