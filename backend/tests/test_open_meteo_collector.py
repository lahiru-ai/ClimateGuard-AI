"""
Unit tests for Open-Meteo Collector, NBRO Reference Thresholds, Units, Timestamps, and Error Handling.
"""

import json
import unittest
from datetime import datetime, timedelta, timezone

from backend.config import KEY_MONITORING_STATIONS
from backend.src.data.open_meteo_collector import (
    COLOMBO_TZ,
    DataFetchError,
    EnvironmentalSnapshot,
    OpenMeteoCollector,
)


class TestOpenMeteoCollector(unittest.TestCase):
    """Test suite for meteorological collection, parsing, and threshold evaluation."""

    def setUp(self):
        self.collector = OpenMeteoCollector(timeout_seconds=5.0)

    def test_invalid_timeout_rejected(self):
        """Collector must reject non-positive timeout_seconds."""
        with self.assertRaises(ValueError):
            OpenMeteoCollector(timeout_seconds=0)
        with self.assertRaises(ValueError):
            OpenMeteoCollector(timeout_seconds=-2.0)

    def test_build_url_explicit_units_and_timezone(self):
        """Verify Open-Meteo URL explicitly requests mm, celsius, and Asia/Colombo."""
        url = self.collector._build_url(6.6828, 80.4034)
        self.assertIn("https://api.open-meteo.com/v1/forecast?", url)
        self.assertIn("precipitation_unit=mm", url)
        self.assertIn("temperature_unit=celsius", url)
        self.assertIn("timezone=Asia%2FColombo", url)
        self.assertIn("precipitation", url)
        self.assertIn("soil_moisture_0_to_1cm", url)

    def test_nbro_alert_thresholds_verified_criteria(self):
        """Verify NBRO strict '>' criteria: >75/100/150 mm (24h) and >75 mm (1h)."""
        # At or below 75mm in 24h -> NONE
        lvl, _ = self.collector.evaluate_nbro_alert(rain_1h=75.0, rain_24h=75.0)
        self.assertEqual(lvl, "NONE")

        # Level 1 (Yellow): > 75mm in 24h
        lvl, _ = self.collector.evaluate_nbro_alert(rain_1h=5.0, rain_24h=75.1)
        self.assertEqual(lvl, "LEVEL_1_YELLOW")

        # Level 2 (Amber): > 100mm in 24h
        lvl, _ = self.collector.evaluate_nbro_alert(rain_1h=10.0, rain_24h=105.0)
        self.assertEqual(lvl, "LEVEL_2_AMBER")

        # Level 3 (Red): > 150mm in 24h
        lvl, _ = self.collector.evaluate_nbro_alert(rain_1h=10.0, rain_24h=150.1)
        self.assertEqual(lvl, "LEVEL_3_RED")

        # Level 3 (Red): > 75mm in 1h even when 24h <= 150mm
        lvl, _ = self.collector.evaluate_nbro_alert(rain_1h=75.1, rain_24h=80.0)
        self.assertEqual(lvl, "LEVEL_3_RED")

    def test_nbro_alert_rejects_negative_or_nan(self):
        """Negative or NaN rainfall values must raise ValueError."""
        with self.assertRaises(ValueError):
            self.collector.evaluate_nbro_alert(rain_1h=-1.0, rain_24h=10.0)
        with self.assertRaises(ValueError):
            self.collector.evaluate_nbro_alert(rain_1h=1.0, rain_24h=float("nan"))

    def test_parse_api_response_accumulation_and_timestamps(self):
        """Verify exact 1h, 24h, 72h sums, missing value handling, and +05:30 timestamp alignment."""
        base_dt = datetime(2026, 11, 22, 0, 0, tzinfo=COLOMBO_TZ)
        # 80 hourly entries (72 past + 8 forecast)
        times = [(base_dt + timedelta(hours=i)).strftime("%Y-%m-%dT%H:00") for i in range(80)]
        # Put 1.0 mm/h for hours 0..47, 2.0 mm/h for hours 48..71, and None at hour 70
        precip = [1.0] * 48 + [2.0] * 24 + [0.5] * 8
        precip[70] = None  # Simulate 1 missing hour inside the 24h window

        payload = {
            "hourly_units": {"precipitation": "mm"},
            "hourly": {
                "time": times,
                "precipitation": precip,
                "soil_moisture_0_to_1cm": [0.36] * 80,
                "soil_moisture_1_to_3cm": [0.36] * 80,
                "soil_moisture_3_to_9cm": [0.30] * 80,
                "soil_moisture_9_to_27cm": [0.30] * 80,
                "temperature_2m": [27.0] * 80,
            },
        }
        raw_bytes = json.dumps(payload).encode("utf-8")
        # Reference time = index 71 (2026-11-24T23:00+05:30)
        ref_time = base_dt + timedelta(hours=71)

        snap = self.collector.parse_api_response("KG-RAT", payload, raw_bytes, reference_time=ref_time)

        self.assertEqual(snap.timestamp, "2026-11-24T23:00+05:30")
        self.assertEqual(snap.precipitation_unit, "mm")
        self.assertEqual(snap.precipitation_last_1h_mm, 2.0)
        self.assertEqual(snap.missing_hours_24h, 1)
        # 24h window is indices 48..71 -> 23 non-null hours * 2.0 = 46.0 mm
        self.assertEqual(snap.precipitation_last_24h_mm, 46.0)
        # 72h window is indices 0..71 -> 48*1.0 + 23*2.0 = 94.0 mm
        self.assertEqual(snap.precipitation_last_72h_mm, 94.0)
        self.assertFalse(snap.is_synthetic)
        self.assertIn("Open-Meteo.com", snap.attribution)

    def test_parse_api_response_rejects_invalid_units_and_negative_values(self):
        """Reject non-mm precipitation units and negative rainfall values."""
        bad_unit_payload = {
            "hourly_units": {"precipitation": "inch"},
            "hourly": {"time": ["2026-11-25T10:00"], "precipitation": [1.0]},
        }
        with self.assertRaises(DataFetchError):
            self.collector.parse_api_response("KG-RAT", bad_unit_payload, b"{}")

        neg_payload = {
            "hourly_units": {"precipitation": "mm"},
            "hourly": {"time": ["2026-11-25T10:00"], "precipitation": [-5.0]},
        }
        with self.assertRaises(DataFetchError):
            self.collector.parse_api_response("KG-RAT", neg_payload, b"{}")

        missing_hourly = {"latitude": 6.68}
        with self.assertRaises(DataFetchError):
            self.collector.parse_api_response("KG-RAT", missing_hourly, b"{}")

    def test_synthetic_snapshot_explicitly_labelled(self):
        """Synthetic test data must be explicitly flagged is_synthetic=True and labelled SYNTHETIC."""
        snapshot = self.collector.generate_synthetic_test_snapshot("KG-RAT", scenario="SYNTHETIC_MONSOON")
        self.assertIsInstance(snapshot, EnvironmentalSnapshot)
        self.assertEqual(snapshot.station_id, "KG-RAT")
        self.assertTrue(snapshot.is_synthetic)
        self.assertIn("SYNTHETIC", snapshot.data_source)

    def test_invalid_station_id_raises_error(self):
        """Invalid station ID must raise KeyError without crashing unhandled."""
        with self.assertRaises(KeyError):
            self.collector.fetch_station_weather("NON_EXISTENT_STATION")

    def test_basin_summary_aggregation_synthetic_fallback(self):
        """Basin summary with synthetic fallback must compile all registered stations."""
        summary = self.collector.fetch_basin_summary(allow_synthetic_fallback=True)
        self.assertIn("stations", summary)
        self.assertEqual(summary["stations_count"], len(KEY_MONITORING_STATIONS))
        self.assertIn("KG-RAT", summary["stations"])
        self.assertIn("KG-KAL", summary["stations"])


if __name__ == "__main__":
    unittest.main()
