"""
Day 15 Integration & Unit Tests: Automated Weather Data Integration
Covers:
- Open-Meteo response parsing, all 9 stations, API failures & timeouts (mocked, offline)
- Invalid payloads, missing hourly intervals, duplicate records, timezone handling
- Forecast vs. history separation, provenance & synthetic-data exclusion
- SQLite persistence & collection audit logs
- CausalFeatureEngineer rainfall accumulations (1h, 3h, 6h, 24h, 72h, API_7d)
- Automatic flood, landslide, and combined assessments + Insufficient Data behavior
- Weather & automatic assessment FastAPI endpoints + admin-key protection
"""

from datetime import datetime, timedelta
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

from backend.config import KEY_MONITORING_STATIONS
from backend.src.api.v1 import routes as api_routes
from backend.src.api.v1 import weather_routes
from backend.src.data.open_meteo_collector import COLOMBO_TZ, OpenMeteoCollector
from backend.src.data.weather_repository import (
    SQLiteWeatherRepository,
    WeatherObservationRecord,
)
from backend.src.features.data_quality import DataQualityError
from backend.src.gis.terrain_service import TerrainService
from backend.src.services.assessment_service import AssessmentService
from backend.src.services.weather_service import WeatherService
from backend.tests.test_api_v1 import _asgi_request


def _build_mock_open_meteo_payload(
    ref_hour: datetime,
    past_hours: int = 75,
    forecast_hours: int = 24,
    rain_per_hour: float = 2.0,
    null_indices: set[int] | None = None,
    precip_unit: str = "mm",
) -> dict:
    """Create a deterministic mock Open-Meteo hourly JSON payload."""
    null_indices = null_indices or set()
    start = ref_hour - timedelta(hours=past_hours - 1)
    total = past_hours + forecast_hours
    times = []
    precip = []
    rain = []
    sm1 = []
    sm2 = []
    sm3 = []
    sm4 = []
    temp = []

    for i in range(total):
        t = start + timedelta(hours=i)
        times.append(t.strftime("%Y-%m-%dT%H:00"))
        if i in null_indices:
            precip.append(None)
            rain.append(None)
            sm1.append(None)
            sm2.append(None)
            sm3.append(None)
            sm4.append(None)
            temp.append(None)
        else:
            # Give future forecast hours distinctly higher rain (99.0) to test anti-contamination
            val = 99.0 if t > ref_hour else rain_per_hour
            precip.append(val)
            rain.append(val)
            sm1.append(0.36)
            sm2.append(0.38)
            sm3.append(0.34)
            sm4.append(0.35)
            temp.append(26.5)

    return {
        "latitude": 6.6828,
        "longitude": 80.4034,
        "timezone": "Asia/Colombo",
        "hourly_units": {
            "time": "iso8601",
            "precipitation": precip_unit,
            "rain": precip_unit,
            "temperature_2m": "°C",
        },
        "hourly": {
            "time": times,
            "precipitation": precip,
            "rain": rain,
            "soil_moisture_0_to_1cm": sm1,
            "soil_moisture_1_to_3cm": sm2,
            "soil_moisture_3_to_9cm": sm3,
            "soil_moisture_9_to_27cm": sm4,
            "temperature_2m": temp,
        },
    }


class TestWeatherIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_weather.db"
        self.repo = SQLiteWeatherRepository(db_path=self.db_path)
        self.collector = OpenMeteoCollector(
            cache_dir=Path(self.tmp_dir.name) / "raw",
            timeout_seconds=5.0,
        )
        self.weather_service = WeatherService(
            repository=self.repo,
            collector=self.collector,
            stale_after_hours=3.0,
        )
        empty_dem = Path(self.tmp_dir.name) / "empty_dem"
        empty_dem.mkdir()
        self.assessment_service = AssessmentService(
            weather_service=self.weather_service,
            terrain_service=TerrainService(dem_dir=empty_dem),
        )
        self.ref_hour = datetime.now(COLOMBO_TZ).replace(minute=0, second=0, microsecond=0)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_collect_all_nine_stations_and_persistence(self):
        payload = _build_mock_open_meteo_payload(self.ref_hour, past_hours=75, forecast_hours=24, rain_per_hour=2.0)

        with patch.object(
            self.collector,
            "fetch_raw_payload",
            return_value=(payload, json.dumps(payload).encode("utf-8")),
        ):
            run = self.weather_service.collect_all_stations(
                trigger_type="scheduled",
                reference_time=self.ref_hour,
            )

        self.assertEqual(run.stations_attempted, 9)
        self.assertEqual(run.stations_succeeded, 9)
        self.assertEqual(run.stations_failed, 0)
        self.assertEqual(run.status, "success")

        overview = self.weather_service.get_stations_overview(reference_time=self.ref_hour)
        self.assertEqual(overview["total_stations"], 9)
        self.assertEqual(overview["stations_with_data"], 9)
        returned_ids = {s["station_id"] for s in overview["stations"]}
        self.assertEqual(returned_ids, set(KEY_MONITORING_STATIONS.keys()))

    def test_forecast_separation_and_rainfall_accumulations(self):
        # Past 75h have 2.0 mm/h; forecast 24h have 99.0 mm/h (must NOT leak into past accumulations!)
        payload = _build_mock_open_meteo_payload(self.ref_hour, past_hours=75, forecast_hours=24, rain_per_hour=2.0)
        with patch.object(
            self.collector,
            "fetch_raw_payload",
            return_value=(payload, json.dumps(payload).encode("utf-8")),
        ):
            self.weather_service.collect_station("KG-RAT", reference_time=self.ref_hour)

        detail = self.weather_service.get_station_weather_detail("KG-RAT", reference_time=self.ref_hour)
        self.assertAlmostEqual(detail["rain_1h_mm"], 2.0, places=2)
        self.assertAlmostEqual(detail["rain_3h_mm"], 6.0, places=2)
        self.assertAlmostEqual(detail["rain_6h_mm"], 12.0, places=2)
        self.assertAlmostEqual(detail["rain_24h_mm"], 48.0, places=2)
        self.assertAlmostEqual(detail["rain_72h_mm"], 144.0, places=2)
        self.assertEqual(detail["forecast_hours_count"], 24)
        self.assertAlmostEqual(detail["forecast_next_24h_rain_mm"], 24 * 99.0, places=1)
        self.assertEqual(detail["provenance"], "model_estimated")
        self.assertFalse(detail["is_synthetic"])

        history = self.weather_service.get_station_history("KG-RAT", limit=100, reference_time=self.ref_hour)
        forecast = self.weather_service.get_station_forecast("KG-RAT", limit=48, reference_time=self.ref_hour)
        self.assertEqual(len(history), 75)
        self.assertEqual(len(forecast), 24)
        self.assertTrue(all(not r["is_forecast"] for r in history))
        self.assertTrue(all(r["is_forecast"] for r in forecast))
        self.assertTrue(all(r["observation_timestamp"].endswith("+05:30") for r in history))

    def test_api_failure_and_timeout_do_not_fabricate_zero_rainfall(self):
        payload = _build_mock_open_meteo_payload(self.ref_hour, past_hours=24, forecast_hours=4, rain_per_hour=1.0)
        raw_bytes = json.dumps(payload).encode("utf-8")

        class _MockResp:
            def __init__(self, data: bytes):
                self._data = data

            def read(self) -> bytes:
                return self._data

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def urlopen_side_effect(req, timeout=8.0):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            # Ellagawa lat=6.7400, Putupaula lat=6.6900
            if "latitude=6.7400" in url:
                raise TimeoutError("Simulated timeout")
            if "latitude=6.6900" in url:
                raise urllib.error.URLError("Simulated network error")
            return _MockResp(raw_bytes)

        with patch("urllib.request.urlopen", side_effect=urlopen_side_effect):
            run = self.weather_service.collect_all_stations(
                trigger_type="manual_admin",
                reference_time=self.ref_hour,
            )

        self.assertEqual(run.status, "partial_failure")
        self.assertEqual(run.stations_succeeded, 7)
        self.assertEqual(run.stations_failed, 2)

        # Failed stations must have no data (None, NOT 0.0)
        ell = self.weather_service.get_station_weather_detail("KG-ELL", reference_time=self.ref_hour)
        self.assertFalse(ell["data_available"])
        self.assertIsNone(ell["rain_1h_mm"])
        self.assertIsNone(ell["rain_24h_mm"])

    def test_invalid_payloads_rejected(self):
        bad_unit = _build_mock_open_meteo_payload(self.ref_hour, precip_unit="inch")
        with self.assertRaises(DataQualityError):
            self.weather_service.validate_and_split_payload("KG-RAT", bad_unit, reference_time=self.ref_hour)

        neg_precip = _build_mock_open_meteo_payload(self.ref_hour, past_hours=3, forecast_hours=0)
        neg_precip["hourly"]["precipitation"][0] = -1.5
        with self.assertRaises(DataQualityError):
            self.weather_service.validate_and_split_payload("KG-RAT", neg_precip, reference_time=self.ref_hour)

    def test_missing_hourly_intervals_preserved_and_thresholded(self):
        # Null out the last 10 hours of the 75-hour window -> >25% missing in 24h (10/24) and 100% in 1h
        null_indices = set(range(65, 75))
        payload = _build_mock_open_meteo_payload(
            self.ref_hour, past_hours=75, forecast_hours=0, rain_per_hour=3.0, null_indices=null_indices
        )
        with patch.object(
            self.collector,
            "fetch_raw_payload",
            return_value=(payload, json.dumps(payload).encode("utf-8")),
        ):
            self.weather_service.collect_station("KG-RAT", reference_time=self.ref_hour)

        detail = self.weather_service.get_station_weather_detail("KG-RAT", reference_time=self.ref_hour)
        self.assertIsNone(detail["rain_1h_mm"])
        self.assertIsNone(detail["rain_24h_mm"])
        self.assertEqual(detail["missing_hours_24h"], 10)

    def test_duplicate_prevention_and_synthetic_rejection(self):
        rec = WeatherObservationRecord(
            station_id="KG-RAT",
            latitude=6.6828,
            longitude=80.4034,
            observation_timestamp=self.ref_hour.isoformat(),
            collection_timestamp=self.ref_hour.isoformat(),
            precipitation_mm=5.0,
            rain_mm=5.0,
            soil_moisture_0_to_1cm=0.3,
            soil_moisture_1_to_3cm=0.3,
            soil_moisture_3_to_9cm=0.3,
            soil_moisture_9_to_27cm=0.3,
            temperature_2m_c=27.0,
            data_source="Open-Meteo",
            provenance="model_estimated",
            is_synthetic=False,
            validation_status="VALIDATED",
            is_forecast=False,
        )
        self.repo.upsert_observations([rec, rec])
        rows = self.repo.get_observations("KG-RAT", is_forecast=False, limit=10)
        self.assertEqual(len(rows), 1)

        synth_rec = WeatherObservationRecord(
            station_id="KG-RAT",
            latitude=6.6828,
            longitude=80.4034,
            observation_timestamp=self.ref_hour.isoformat(),
            collection_timestamp=self.ref_hour.isoformat(),
            precipitation_mm=5.0,
            rain_mm=5.0,
            soil_moisture_0_to_1cm=None,
            soil_moisture_1_to_3cm=None,
            soil_moisture_3_to_9cm=None,
            soil_moisture_9_to_27cm=None,
            temperature_2m_c=27.0,
            data_source="SYNTHETIC",
            provenance="synthetic_test_data",
            is_synthetic=True,
            validation_status="SYNTHETIC",
            is_forecast=False,
        )
        with self.assertRaises(ValueError):
            self.repo.upsert_observations([synth_rec])

    def test_automatic_assessments_with_and_without_data(self):
        # 1. Empty repository -> Insufficient Data (never false low risk)
        flood_empty = self.assessment_service.assess_flood_automatic("KG-RAT", reference_time=self.ref_hour)
        landslide_empty = self.assessment_service.assess_landslide_automatic("KG-RAT", reference_time=self.ref_hour)
        self.assertEqual(flood_empty["risk_category"], "Insufficient Data")
        self.assertEqual(landslide_empty["risk_category"], "Insufficient Data")
        self.assertEqual(flood_empty["evidence_quality"], "Insufficient")

        # 2. Populate valid data -> evaluates risk using collected weather
        payload = _build_mock_open_meteo_payload(self.ref_hour, past_hours=75, forecast_hours=12, rain_per_hour=3.0)
        with patch.object(
            self.collector,
            "fetch_raw_payload",
            return_value=(payload, json.dumps(payload).encode("utf-8")),
        ):
            self.weather_service.collect_station("KG-RAT", reference_time=self.ref_hour)

        flood_ok = self.assessment_service.assess_flood_automatic("KG-RAT", reference_time=self.ref_hour)
        landslide_ok = self.assessment_service.assess_landslide_automatic("KG-RAT", reference_time=self.ref_hour)
        self.assertNotEqual(flood_ok["risk_category"], "Insufficient Data")
        self.assertFalse(flood_ok["is_official_warning"])
        self.assertFalse(flood_ok["is_synthetic"])
        self.assertEqual(flood_ok["model_calibration_status"], "UNVALIDATED_PROVISIONAL_WEIGHTS")
        # Landslide must preserve missing DEM/soil/geology status
        self.assertIn("slope_degrees", landslide_ok["missing_features"])

    def test_weather_and_automatic_api_endpoints_with_admin_auth(self):
        # Swap module-level services to isolated test repository
        orig_ws = weather_routes.weather_service
        orig_as_ws = api_routes._service.weather_service
        weather_routes.weather_service = self.weather_service
        api_routes._service.weather_service = self.weather_service
        try:
            # Without CG_ADMIN_API_KEY configured -> 503
            with patch.dict("os.environ", {"CG_ADMIN_API_KEY": ""}, clear=False):
                st_503, _, _ = _asgi_request("POST", "/api/v1/weather/collect")
                self.assertEqual(st_503, 503)

            # Wrong admin key -> 403
            with patch.dict("os.environ", {"CG_ADMIN_API_KEY": "secret-admin-key"}, clear=False):
                st_403, _, _ = _asgi_request(
                    "POST",
                    "/api/v1/weather/collect",
                    extra_headers={"X-Admin-Key": "wrong"},
                )
                self.assertEqual(st_403, 403)

                payload = _build_mock_open_meteo_payload(self.ref_hour, past_hours=24, forecast_hours=6, rain_per_hour=1.5)
                with patch.object(
                    self.collector,
                    "fetch_raw_payload",
                    return_value=(payload, json.dumps(payload).encode("utf-8")),
                ):
                    st_200, _, body_200 = _asgi_request(
                        "POST",
                        "/api/v1/weather/collect",
                        extra_headers={"X-Admin-Key": "secret-admin-key"},
                    )
                self.assertEqual(st_200, 200)
                self.assertEqual(json.loads(body_200.decode("utf-8"))["stations_succeeded"], 9)

            self.assertEqual(_asgi_request("GET", "/api/v1/weather/summary")[0], 200)
            self.assertEqual(_asgi_request("GET", "/api/v1/weather/stations")[0], 200)
            self.assertEqual(_asgi_request("GET", "/api/v1/weather/stations/KG-RAT")[0], 200)
            self.assertEqual(_asgi_request("GET", "/api/v1/weather/stations/INVALID")[0], 404)
            self.assertEqual(_asgi_request("GET", "/api/v1/weather/history/KG-RAT")[0], 200)
            self.assertEqual(_asgi_request("GET", "/api/v1/weather/forecast/KG-RAT")[0], 200)
            self.assertEqual(_asgi_request("GET", "/api/v1/weather/status")[0], 200)

            r_flood = _asgi_request("POST", "/api/v1/assessments/flood/automatic", json_body={"station_id": "KG-RAT"})
            self.assertEqual(r_flood[0], 200)
            r_land = _asgi_request("POST", "/api/v1/assessments/landslide/automatic", json_body={"station_id": "KG-RAT"})
            self.assertEqual(r_land[0], 200)
            r_comb = _asgi_request("POST", "/api/v1/assessments/combined/automatic", json_body={"station_id": "KG-RAT"})
            self.assertEqual(r_comb[0], 200)
        finally:
            weather_routes.weather_service = orig_ws
            api_routes._service.weather_service = orig_as_ws

    def test_api_7d_insufficient_vs_192h_and_missing_block_regression(self):
        # 1. 95h history -> api_7d_mm must be None (not 0.0), api_7d_available=False
        p95 = _build_mock_open_meteo_payload(self.ref_hour, past_hours=95, forecast_hours=4, rain_per_hour=2.0)
        with patch.object(
            self.collector,
            "fetch_raw_payload",
            return_value=(p95, json.dumps(p95).encode("utf-8")),
        ):
            self.weather_service.collect_station("KG-RAT", reference_time=self.ref_hour)

        d95 = self.weather_service.get_station_weather_detail("KG-RAT", reference_time=self.ref_hour)
        self.assertIsNone(d95["api_7d_mm"])
        self.assertFalse(d95["api_7d_available"])
        self.assertIn("192h", d95["api_7d_status_reason"])
        self.assertEqual(d95["data_quality_status"], "PARTIAL_MISSING")

        # 2. 192h history -> api_7d_mm computed across 7 prior 24h blocks
        p192 = _build_mock_open_meteo_payload(self.ref_hour, past_hours=192, forecast_hours=4, rain_per_hour=1.0)
        with patch.object(
            self.collector,
            "fetch_raw_payload",
            return_value=(p192, json.dumps(p192).encode("utf-8")),
        ):
            self.weather_service.collect_station("KG-ELL", reference_time=self.ref_hour)

        d192 = self.weather_service.get_station_weather_detail("KG-ELL", reference_time=self.ref_hour)
        expected_api = round(sum((0.85 ** day) * 24.0 for day in range(1, 8)), 3)
        self.assertTrue(d192["api_7d_available"])
        self.assertAlmostEqual(d192["api_7d_mm"], expected_api, places=2)
        self.assertEqual(d192["data_quality_status"], "VALID")

        # 3. 192h history with >25% missing in an antecedent day (7 missing hours) -> api_7d_mm None
        p_gap = _build_mock_open_meteo_payload(
            self.ref_hour,
            past_hours=192,
            forecast_hours=0,
            rain_per_hour=1.0,
            null_indices=set(range(30, 37)),
        )
        with patch.object(
            self.collector,
            "fetch_raw_payload",
            return_value=(p_gap, json.dumps(p_gap).encode("utf-8")),
        ):
            self.weather_service.collect_station("KG-PUT", reference_time=self.ref_hour)
        d_gap = self.weather_service.get_station_weather_detail("KG-PUT", reference_time=self.ref_hour)
        self.assertIsNone(d_gap["api_7d_mm"])
        self.assertFalse(d_gap["api_7d_available"])

    def test_soil_moisture_units_clamping_and_null_preservation(self):
        p_soil = _build_mock_open_meteo_payload(self.ref_hour, past_hours=4, forecast_hours=0, rain_per_hour=0.0)
        # Set latest hour soil moisture to 0.50 m3/m3 (>0.45 nominal porosity -> clamped 100.0%)
        for k in (
            "soil_moisture_0_to_1cm",
            "soil_moisture_1_to_3cm",
            "soil_moisture_3_to_9cm",
            "soil_moisture_9_to_27cm",
        ):
            p_soil["hourly"][k][-1] = 0.50

        with patch.object(
            self.collector,
            "fetch_raw_payload",
            return_value=(p_soil, json.dumps(p_soil).encode("utf-8")),
        ):
            self.weather_service.collect_station("KG-RAT", reference_time=self.ref_hour)

        detail = self.weather_service.get_station_weather_detail("KG-RAT", reference_time=self.ref_hour)
        self.assertEqual(detail["soil_moisture_unit_raw"], "m³/m³")
        self.assertEqual(detail["soil_moisture_0_to_1cm"], 0.50)
        self.assertEqual(detail["soil_moisture_0_to_7cm_pct"], 100.0)
        self.assertEqual(detail["soil_moisture_7_to_28cm_pct"], 100.0)

        # Missing soil moisture must stay None, never 0.0
        p_null = _build_mock_open_meteo_payload(
            self.ref_hour, past_hours=4, forecast_hours=0, rain_per_hour=1.0, null_indices={3}
        )
        with patch.object(
            self.collector,
            "fetch_raw_payload",
            return_value=(p_null, json.dumps(p_null).encode("utf-8")),
        ):
            self.weather_service.collect_station("KG-KAL", reference_time=self.ref_hour)
        d_null = self.weather_service.get_station_weather_detail("KG-KAL", reference_time=self.ref_hour)
        self.assertIsNone(d_null["soil_moisture_0_to_7cm_pct"])
        self.assertIsNone(d_null["soil_moisture_0_to_1cm"])

    def test_asia_colombo_midnight_boundary_and_forecast_upgrade(self):
        t_23 = datetime(2026, 11, 26, 23, 0, tzinfo=COLOMBO_TZ)
        p1 = _build_mock_open_meteo_payload(t_23, past_hours=24, forecast_hours=3, rain_per_hour=2.0)
        with patch.object(
            self.collector,
            "fetch_raw_payload",
            return_value=(p1, json.dumps(p1).encode("utf-8")),
        ):
            self.weather_service.collect_station("KG-RAT", reference_time=t_23)

        fc_before = self.weather_service.get_station_forecast("KG-RAT", reference_time=t_23)
        self.assertEqual(len(fc_before), 3)
        self.assertEqual(fc_before[0]["observation_timestamp"], "2026-11-27T00:00:00+05:30")

        # Advance 2 hours past midnight -> 00:00 and 01:00 become past/current without duplicates
        t_01 = datetime(2026, 11, 27, 1, 0, tzinfo=COLOMBO_TZ)
        p2 = _build_mock_open_meteo_payload(t_01, past_hours=26, forecast_hours=1, rain_per_hour=2.0)
        with patch.object(
            self.collector,
            "fetch_raw_payload",
            return_value=(p2, json.dumps(p2).encode("utf-8")),
        ):
            self.weather_service.collect_station("KG-RAT", reference_time=t_01)

        hist_after = self.weather_service.get_station_history("KG-RAT", limit=100, reference_time=t_01)
        ts_list = [r["observation_timestamp"] for r in hist_after]
        self.assertEqual(len(ts_list), len(set(ts_list)))
        self.assertIn("2026-11-27T00:00:00+05:30", ts_list)
        self.assertIn("2026-11-27T01:00:00+05:30", ts_list)
