"""
Tests for Dynamic, Time-Aware, Weather-Integrated Risk Map Point Assessment.
Covers:
- Two locations with different weather inputs
- Same location with different valid rainfall inputs
- Same location with unchanged inputs (input_signature detection)
- Missing and stale weather data (never substituting 0.0 for missing)
- Forecast vs. current/past separation
- API failure and recovery
- Point DEM terrain extraction & unvalidated hydrology exclusion
- FastAPI endpoint integration (/api/v1/assessments/risk-map/point)
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import List, Optional
from fastapi.testclient import TestClient
import pytest

from backend.src.api.main import create_app
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.data.open_meteo_explorer_client import (
    ExplorerUpstreamError,
    HourlyWeatherPoint,
    PointWeatherWindowBundle,
)
from backend.src.services.risk_map_service import RiskMapService


def _make_hourly_series(
    ref_dt: datetime,
    past_rain_mm: Optional[float],
    fc_rain_mm: Optional[float],
    past_hours: int = 72,
    fc_hours: int = 24,
    sm_0_1: Optional[float] = 0.25,
    sm_1_3: Optional[float] = 0.28,
    is_cached: bool = False,
    is_stale: bool = False,
) -> PointWeatherWindowBundle:
    ref_hour = ref_dt.replace(minute=0, second=0, microsecond=0)
    past_pts: List[HourlyWeatherPoint] = []
    for i in range(past_hours - 1, -1, -1):
        ts = (ref_hour - timedelta(hours=i)).isoformat()
        past_pts.append(
            HourlyWeatherPoint(
                timestamp=ts,
                temperature_c=27.5,
                apparent_temperature_c=29.0,
                relative_humidity_pct=84.0,
                precipitation_mm=past_rain_mm,
                rain_mm=past_rain_mm,
                precipitation_probability_pct=50.0,
                weather_code=61 if (past_rain_mm or 0) > 0 else 2,
                weather_condition="Slight rain" if (past_rain_mm or 0) > 0 else "Partly cloudy",
                wind_speed_kmh=10.0,
                wind_direction_deg=210.0,
                wind_gusts_kmh=18.0,
                cloud_cover_pct=70.0,
                visibility_m=10000.0,
                uv_index=2.0,
            )
        )

    fc_pts: List[HourlyWeatherPoint] = []
    for i in range(1, fc_hours + 1):
        ts = (ref_hour + timedelta(hours=i)).isoformat()
        fc_pts.append(
            HourlyWeatherPoint(
                timestamp=ts,
                temperature_c=26.0,
                apparent_temperature_c=28.0,
                relative_humidity_pct=88.0,
                precipitation_mm=fc_rain_mm,
                rain_mm=fc_rain_mm,
                precipitation_probability_pct=80.0,
                weather_code=63 if (fc_rain_mm or 0) > 1.0 else 3,
                weather_condition="Moderate rain" if (fc_rain_mm or 0) > 1.0 else "Overcast",
                wind_speed_kmh=14.0,
                wind_direction_deg=220.0,
                wind_gusts_kmh=24.0,
                cloud_cover_pct=90.0,
                visibility_m=8000.0,
                uv_index=1.0,
            )
        )

    return PointWeatherWindowBundle(
        requested_latitude=6.6828,
        requested_longitude=80.4034,
        grid_latitude=6.68,
        grid_longitude=80.40,
        resolved_latitude=6.6875,
        resolved_longitude=80.375,
        elevation_m=34.0,
        timezone="Asia/Colombo",
        retrieval_timestamp=ref_dt.isoformat(),
        reference_hour_iso=ref_hour.isoformat(),
        forecast_generation_note="Test NWP window",
        generation_time_ms=1.2,
        past_current_hours=past_pts,
        forecast_hours=fc_pts,
        soil_moisture_0_to_1cm=sm_0_1,
        soil_moisture_1_to_3cm=sm_1_3,
        is_cached=is_cached,
        is_stale=is_stale,
        cache_age_seconds=120.0 if is_cached else 0.0,
    )


class _StubExplorerClient:
    def __init__(self, handler):
        self._handler = handler
        self.ATTRIBUTION = "Weather data by Open-Meteo.com (CC-BY 4.0)"

    @staticmethod
    def validate_wgs84(lat: float, lon: float) -> None:
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            raise ValueError("Invalid WGS84")

    async def fetch_point_weather_window(
        self,
        latitude: float,
        longitude: float,
        past_days: int = 3,
        forecast_hours: int = 24,
        reference_time: Optional[datetime] = None,
    ) -> PointWeatherWindowBundle:
        return self._handler(latitude, longitude, reference_time)


@pytest.mark.anyio
async def test_two_locations_different_weather_inputs():
    ref_dt = datetime(2026, 12, 5, 14, 0, tzinfo=COLOMBO_TZ)

    def handler(lat, lon, _rt):
        if lat > 6.65:  # Ratnapura area: heavy rain
            return _make_hourly_series(ref_dt, past_rain_mm=4.0, fc_rain_mm=1.0)
        # Kalutara coastal area: light rain
        return _make_hourly_series(ref_dt, past_rain_mm=0.1, fc_rain_mm=0.2)

    svc = RiskMapService(explorer_client=_StubExplorerClient(handler))
    res_high = await svc.assess_point(6.6828, 80.4034, mode="live_weather", reference_time=ref_dt)
    res_low = await svc.assess_point(6.5854, 79.9607, mode="live_weather", reference_time=ref_dt)

    assert res_high["weather_summary"]["rain_24h_mm"] == pytest.approx(96.0)
    assert res_low["weather_summary"]["rain_24h_mm"] == pytest.approx(2.4)
    assert res_high["current_assessment"]["flood"]["provisional_composite_index"] > (
        res_low["current_assessment"]["flood"]["provisional_composite_index"]
    )
    assert res_high["input_signature"] != res_low["input_signature"]


@pytest.mark.anyio
async def test_same_location_different_rainfall_and_unchanged_inputs():
    ref_dt = datetime(2026, 12, 5, 14, 0, tzinfo=COLOMBO_TZ)
    state = {"rain": 0.5}

    def handler(_lat, _lon, _rt):
        return _make_hourly_series(ref_dt, past_rain_mm=state["rain"], fc_rain_mm=0.5)

    svc = RiskMapService(explorer_client=_StubExplorerClient(handler))
    first = await svc.assess_point(6.6828, 80.4034, mode="live_weather", reference_time=ref_dt)
    assert first["inputs_unchanged"] is False

    # Re-run with identical inputs -> inputs_unchanged must be True
    second = await svc.assess_point(
        6.6828,
        80.4034,
        mode="live_weather",
        previous_input_signature=first["input_signature"],
        reference_time=ref_dt,
    )
    assert second["inputs_unchanged"] is True
    assert "not changed" in second["change_summary"].lower()

    # Now rainfall increases -> score must update and inputs_unchanged must be False
    state["rain"] = 5.0
    third = await svc.assess_point(
        6.6828,
        80.4034,
        mode="live_weather",
        previous_input_signature=second["input_signature"],
        reference_time=ref_dt,
    )
    assert third["inputs_unchanged"] is False
    assert third["weather_summary"]["rain_24h_mm"] == pytest.approx(120.0)
    assert third["current_assessment"]["flood"]["provisional_composite_index"] > (
        first["current_assessment"]["flood"]["provisional_composite_index"]
    )


@pytest.mark.anyio
async def test_missing_and_stale_weather_data_preserves_none():
    ref_dt = datetime(2026, 12, 5, 14, 0, tzinfo=COLOMBO_TZ)

    def stale_missing_handler(_lat, _lon, _rt):
        return _make_hourly_series(
            ref_dt,
            past_rain_mm=None,
            fc_rain_mm=None,
            sm_0_1=None,
            sm_1_3=None,
            is_cached=True,
            is_stale=True,
        )

    svc = RiskMapService(explorer_client=_StubExplorerClient(stale_missing_handler))
    res = await svc.assess_point(6.6828, 80.4034, mode="live_weather", reference_time=ref_dt)

    # Missing rainfall must NEVER be coerced to 0.0
    assert res["weather_summary"]["rain_1h_mm"] is None
    assert res["weather_summary"]["rain_24h_mm"] is None
    assert res["weather_summary"]["soil_moisture_pct"] is None
    assert res["weather_summary"]["freshness_status"] == "stale_cached_fallback"
    assert res["current_assessment"]["flood"]["risk_category"] == "Insufficient Data"
    assert res["current_assessment"]["landslide"]["risk_category"] == "Insufficient Data"


@pytest.mark.anyio
async def test_forecast_vs_current_separation():
    ref_dt = datetime(2026, 12, 5, 14, 0, tzinfo=COLOMBO_TZ)

    def handler(_lat, _lon, _rt):
        # Quiet past (0.0 mm/h), heavy forecast (6.0 mm/h = 144 mm/24h)
        return _make_hourly_series(ref_dt, past_rain_mm=0.0, fc_rain_mm=6.0)

    svc = RiskMapService(explorer_client=_StubExplorerClient(handler))
    res = await svc.assess_point(6.6828, 80.4034, mode="live_weather", reference_time=ref_dt)

    assert res["weather_summary"]["rain_24h_mm"] == pytest.approx(0.0)
    assert res["weather_summary"]["forecast_next_24h_rain_mm"] == pytest.approx(144.0)
    assert res["current_assessment"]["flood"]["is_forecast_projection"] is False
    assert res["forecast_assessment"] is not None
    assert res["forecast_assessment"]["flood"]["is_forecast_projection"] is True
    assert "not observed rainfall" in res["forecast_assessment"]["flood"]["input_basis_note"].lower()
    assert res["forecast_assessment"]["flood"]["provisional_composite_index"] > (
        res["current_assessment"]["flood"]["provisional_composite_index"]
    )


@pytest.mark.anyio
async def test_api_failure_and_recovery():
    ref_dt = datetime(2026, 12, 5, 14, 0, tzinfo=COLOMBO_TZ)
    fail_mode = {"fail": True}

    def handler(_lat, _lon, _rt):
        if fail_mode["fail"]:
            raise ExplorerUpstreamError("Simulated Open-Meteo timeout")
        return _make_hourly_series(ref_dt, past_rain_mm=2.0, fc_rain_mm=1.0)

    svc = RiskMapService(explorer_client=_StubExplorerClient(handler))
    failed_res = await svc.assess_point(6.6828, 80.4034, mode="live_weather", reference_time=ref_dt)
    assert failed_res["weather_summary"]["weather_available"] is False
    assert "timeout" in failed_res["weather_summary"]["error"].lower()
    assert failed_res["current_assessment"]["flood"]["risk_category"] == "Insufficient Data"

    # Recovery
    fail_mode["fail"] = False
    recovered_res = await svc.assess_point(
        6.6828,
        80.4034,
        mode="live_weather",
        previous_input_signature=failed_res["input_signature"],
        reference_time=ref_dt,
    )
    assert recovered_res["weather_summary"]["weather_available"] is True
    assert recovered_res["inputs_unchanged"] is False
    assert recovered_res["weather_summary"]["rain_24h_mm"] == pytest.approx(48.0)


def test_risk_map_endpoint_synthetic_and_outside_sri_lanka():
    app = create_app()
    with TestClient(app) as client:
        # Synthetic test mode should work without external network
        resp = client.post(
            "/api/v1/assessments/risk-map/point",
            json={
                "latitude": 6.6828,
                "longitude": 80.4034,
                "mode": "synthetic_test",
                "rain_1h": 15.0,
                "rain_24h": 110.0,
                "rain_72h": 180.0,
                "soil_moisture_pct": 75.0,
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["mode"] == "synthetic_test"
        assert body["terrain_context"]["hydrology_validated"] is False
        assert body["river_context"]["is_verified_river_geometry"] is False
        assert body["current_assessment"]["flood"]["is_official_warning"] is False
        assert body["current_assessment"]["landslide"]["is_official_warning"] is False
        assert body["current_assessment"]["landslide"]["nbro_reference_check"]["criterion_level"] == "NOT_APPLICABLE_SYNTHETIC"
        assert body["location"]["assessment_scope"] == "kalu_ganga_study_area_prototype"

        # Outside Sri Lanka must be rejected cleanly with HTTP 422
        bad = client.post(
            "/api/v1/assessments/risk-map/point",
            json={
                "latitude": 25.0,
                "longitude": 80.4,
                "mode": "synthetic_test",
            },
        )
        assert bad.status_code == 422


@pytest.mark.anyio
async def test_outside_kalu_ganga_exploratory_scope_and_missing_terrain_transparency():
    ref_dt = datetime(2026, 12, 5, 14, 0, tzinfo=COLOMBO_TZ)

    def handler(_lat, _lon, _rt):
        return _make_hourly_series(ref_dt, past_rain_mm=1.0, fc_rain_mm=2.0)

    svc = RiskMapService(explorer_client=_StubExplorerClient(handler))
    res = await svc.assess_point(6.9271, 79.8612, mode="live_weather", reference_time=ref_dt)

    assert res["location"]["within_kalu_ganga_aoi"] is False
    assert res["location"]["assessment_scope"] == "regional_exploratory_outside_kalu_ganga"
    flood = res["current_assessment"]["flood"]
    landslide = res["current_assessment"]["landslide"]
    assert flood["reduced_capability_due_to_missing_terrain"] is True
    assert landslide["reduced_capability_due_to_missing_terrain"] is True
    assert "terrain_and_drainage" not in flood["contributing_indicators"]
    assert "slope_and_terrain" not in landslide["contributing_indicators"]
    assert flood["uncertainty_report"]["unverified_terrain_information"] is True
    assert "not a calibrated probability" in flood["uncertainty_report"]["prediction_probability_status"].lower()
