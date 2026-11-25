"""
Unit tests for Open-Meteo Collector and NBRO Landslide Alert threshold logic.
"""

import unittest
from backend.src.data.open_meteo_collector import OpenMeteoCollector, EnvironmentalSnapshot
from backend.config import KEY_MONITORING_STATIONS


class TestOpenMeteoCollector(unittest.TestCase):
    """Test suite for meteorological collection and alert categorization."""

    def setUp(self):
        self.collector = OpenMeteoCollector()

    def test_nbro_alert_thresholds(self):
        """Verify strict NBRO landslide alert level transitions."""
        # Baseline normal: < 75mm in 24h
        lvl, _ = self.collector.evaluate_nbro_alert(rain_24h=30.0, rain_72h=50.0)
        self.assertEqual(lvl, "NONE")

        # Level 1 (Yellow): >= 75mm in 24h
        lvl, _ = self.collector.evaluate_nbro_alert(rain_24h=76.5, rain_72h=90.0)
        self.assertEqual(lvl, "LEVEL_1_YELLOW")

        # Level 2 (Amber): >= 100mm in 24h
        lvl, _ = self.collector.evaluate_nbro_alert(rain_24h=105.0, rain_72h=140.0)
        self.assertEqual(lvl, "LEVEL_2_AMBER")

        # Level 3 (Red): >= 150mm in 24h
        lvl, _ = self.collector.evaluate_nbro_alert(rain_24h=152.0, rain_72h=180.0)
        self.assertEqual(lvl, "LEVEL_3_RED")

        # Level 3 (Red) via 72h cumulative trigger (>= 200mm) even if 24h is below 150mm
        lvl, _ = self.collector.evaluate_nbro_alert(rain_24h=110.0, rain_72h=205.0)
        self.assertEqual(lvl, "LEVEL_3_RED")

    def test_benchmark_snapshot_generation(self):
        """Ensure benchmark snapshot generates valid, deterministic environmental data."""
        snapshot = self.collector.fetch_station_weather("KG-RAT", force_benchmark=True)
        self.assertIsInstance(snapshot, EnvironmentalSnapshot)
        self.assertEqual(snapshot.station_id, "KG-RAT")
        self.assertEqual(snapshot.district, "Ratnapura")
        self.assertTrue(snapshot.is_offline_benchmark)
        self.assertGreater(snapshot.precipitation_last_24h_mm, 0.0)
        self.assertGreater(snapshot.soil_moisture_0_to_7cm_pct, 0.0)
        self.assertIn(snapshot.nbro_landslide_alert_level, ["LEVEL_1_YELLOW", "LEVEL_2_AMBER", "LEVEL_3_RED"])

    def test_invalid_station_id_raises_error(self):
        """Invalid station ID must raise KeyError without crashing unhandled."""
        with self.assertRaises(KeyError):
            self.collector.fetch_station_weather("NON_EXISTENT_STATION")

    def test_basin_summary_aggregation(self):
        """Basin summary must compile all registered monitoring stations."""
        summary = self.collector.fetch_basin_summary(force_benchmark=True)
        self.assertIn("stations", summary)
        self.assertEqual(summary["stations_count"], len(KEY_MONITORING_STATIONS))
        self.assertIn("KG-RAT", summary["stations"])
        self.assertIn("KG-KAL", summary["stations"])


if __name__ == "__main__":
    unittest.main()
