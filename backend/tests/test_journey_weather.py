"""
ClimateGuard AI - Journey Weather Phase 2 Tests
Tests JourneyWeatherService, 30-minute nearest-hour matching, batched Open-Meteo
retrieval, partial/unavailable handling, stale cache metadata, and POST /api/v1/journey/report.
All external HTTP calls are mocked via httpx.MockTransport using synthetic fixtures.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional
import httpx
import pytest
from fastapi.testclient import TestClient

from backend.src.api.main import app
from backend.src.api.v1 import journey_routes
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.data.open_meteo_explorer_client import (
    HourlyWeatherPoint,
    OpenMeteoExplorerClient,
)
from backend.src.data.openrouteservice_client import OpenRouteServiceClient
from backend.src.data.ttl_cache import BoundedTTLCache
from backend.src.gis.sri_lanka_boundary_validator import SriLankaBoundaryValidator
from backend.src.services.checkpoint_generator import CheckpointGenerator
from backend.src.services.journey_routing_service import JourneyRoutingService
from backend.src.services.journey_weather_service import (
    JourneyWeatherService,
    _match_hourly_forecast,
)
from backend.tests.test_journey_routing import _synthetic_colombo_kandy_ors_geojson


def _synthetic_open_meteo_batch_item(
    lat: float,
    lon: float,
    start_hour: int = 10,
    hours: int = 8,
    null_rain_hours: tuple[int, ...] = (),
    base_date: Optional[datetime] = None,
) -> dict:
    anchor = (base_date or datetime(2026, 12, 5, 0, 0, tzinfo=COLOMBO_TZ)).replace(
        hour=start_hour % 24, minute=0, second=0, microsecond=0
    )
    times = [(anchor + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(hours)]
    return {
        "latitude": lat,
        "longitude": lon,
        "elevation": 120.0,
        "generationtime_ms": 0.35,
        "timezone": "Asia/Colombo",
        "hourly_units": {"time": "iso8601", "temperature_2m": "°C", "precipitation": "mm", "rain": "mm"},
        "hourly": {
            "time": times,
            "temperature_2m": [round(26.0 + i * 0.5, 1) for i in range(hours)],
            "apparent_temperature": [round(28.0 + i * 0.5, 1) for i in range(hours)],
            "relative_humidity_2m": [75 for _ in range(hours)],
            "precipitation": [None if i in null_rain_hours else round(0.5 + i * 0.2, 2) for i in range(hours)],
            "rain": [None if i in null_rain_hours else round(0.3 + i * 0.2, 2) for i in range(hours)],
            "precipitation_probability": [None if i in null_rain_hours else 40 + i * 5 for i in range(hours)],
            "weather_code": [61 if i >= 2 else 2 for i in range(hours)],
            "wind_speed_10m": [12.0 + i for i in range(hours)],
            "wind_direction_10m": [210 for _ in range(hours)],
            "wind_gusts_kmh": [20.0 + i for i in range(hours)],
            "wind_gusts_10m": [20.0 + i for i in range(hours)],
            "cloud_cover": [60 for _ in range(hours)],
            "visibility": [15000 - i * 500 for i in range(hours)],
            "uv_index": [None if i in null_rain_hours else 5.0 for i in range(hours)],
        },
    }


class TestForecastToArrivalMatching:
    def test_nearest_hour_and_30_minute_tolerance(self):
        pts = [
            HourlyWeatherPoint(
                timestamp="2026-12-05T10:00:00+05:30",
                temperature_c=28.0, apparent_temperature_c=30.0, relative_humidity_pct=70.0,
                precipitation_mm=0.0, rain_mm=0.0, precipitation_probability_pct=10.0,
                weather_code=1, weather_condition="Mainly clear", wind_speed_kmh=10.0,
                wind_direction_deg=180.0, wind_gusts_kmh=15.0, cloud_cover_pct=20.0,
                visibility_m=20000.0, uv_index=6.0,
            ),
            HourlyWeatherPoint(
                timestamp="2026-12-05T12:00:00+05:30",
                temperature_c=30.0, apparent_temperature_c=33.0, relative_humidity_pct=65.0,
                precipitation_mm=2.0, rain_mm=2.0, precipitation_probability_pct=60.0,
                weather_code=61, weather_condition="Slight rain", wind_speed_kmh=14.0,
                wind_direction_deg=200.0, wind_gusts_kmh=22.0, cloud_cover_pct=80.0,
                visibility_m=12000.0, uv_index=4.0,
            ),
        ]

        # 10:20 matches 10:00 with offset -20.0 min
        m1, off1 = _match_hourly_forecast(pts, datetime(2026, 12, 5, 10, 20, tzinfo=COLOMBO_TZ))
        assert m1 is not None and m1.timestamp == "2026-12-05T10:00:00+05:30"
        assert off1 == -20.0

        # 11:40 matches 12:00 with offset +20.0 min
        m2, off2 = _match_hourly_forecast(pts, datetime(2026, 12, 5, 11, 40, tzinfo=COLOMBO_TZ))
        assert m2 is not None and m2.timestamp == "2026-12-05T12:00:00+05:30"
        assert off2 == 20.0

        # 11:00 is 60 min from both 10:00 and 12:00 -> exceeds 30 min tolerance -> None
        m3, off3 = _match_hourly_forecast(pts, datetime(2026, 12, 5, 11, 0, tzinfo=COLOMBO_TZ))
        assert m3 is None and off3 is None


class TestJourneyWeatherService:
    @pytest.mark.anyio
    async def test_complete_journey_report_distinct_hours_and_null_preservation(self):
        ors_client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=_synthetic_colombo_kandy_ors_geojson()))
        )

        om_calls = [0]

        def om_handler(req: httpx.Request) -> httpx.Response:
            om_calls[0] += 1
            lats = req.url.params.get("latitude", "").split(",")
            lons = req.url.params.get("longitude", "").split(",")
            # Make hour 2 (12:00) have null rain/uv to verify null preservation (no interpolation)
            items = [
                _synthetic_open_meteo_batch_item(float(la), float(lo), start_hour=10, hours=6, null_rain_hours=(2,))
                for la, lo in zip(lats, lons)
            ]
            return httpx.Response(200, json=items if len(items) > 1 else items[0])

        om_client = httpx.AsyncClient(transport=httpx.MockTransport(om_handler))

        routing_svc = JourneyRoutingService(
            routing_provider=OpenRouteServiceClient(api_key="k", http_client=ors_client),
            boundary_validator=SriLankaBoundaryValidator(),
            checkpoint_generator=CheckpointGenerator(),
        )
        explorer_cli = OpenMeteoExplorerClient(http_client=om_client)
        svc = JourneyWeatherService(routing_service=routing_svc, explorer_client=explorer_cli)

        ref = datetime(2026, 12, 5, 10, 0, tzinfo=COLOMBO_TZ)
        report = await svc.generate_journey_report(
            origin=(6.9271, 79.8612, "Colombo"),
            destination=(7.2906, 80.6337, "Kandy"),
            stops=[(7.2513, 80.3464, "Kegalle")],
            departure_time="2026-12-05T10:00:00+05:30",
            reference_time=ref,
        )

        assert om_calls[0] == 1  # Single batched Open-Meteo call
        cps = report["checkpoints"]
        assert len(cps) >= 4
        # Origin at 10:00, Destination at 12:10 -> matched hours differ!
        assert cps[0]["forecast_timestamp_used"] == "2026-12-05T10:00:00+05:30"
        assert cps[-1]["forecast_timestamp_used"] == "2026-12-05T12:00:00+05:30"
        assert cps[-1]["forecast_time_offset_minutes"] == -10.0
        # Null rain at 12:00 preserved as None, never interpolated
        assert cps[-1]["weather"]["rain_mm"] is None
        assert cps[-1]["weather"]["uv_index"] is None
        assert cps[0]["provenance"]["is_physical_observation"] is False
        assert cps[0]["provenance"]["is_official_warning"] is False
        assert "was.meteo.gov.lk" in report["official_advisories_separation_note"]

    @pytest.mark.anyio
    async def test_horizon_exceeded_marks_unavailable_and_partial_timeout_with_stale_recovery(self):
        ors_client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=_synthetic_colombo_kandy_ors_geojson()))
        )

        # Only 1 hour (10:00) returned -> later checkpoints (11:00, 12:10) are outside horizon
        def short_om_handler(req: httpx.Request) -> httpx.Response:
            lats = req.url.params.get("latitude", "").split(",")
            lons = req.url.params.get("longitude", "").split(",")
            items = [_synthetic_open_meteo_batch_item(float(la), float(lo), start_hour=10, hours=1) for la, lo in zip(lats, lons)]
            return httpx.Response(200, json=items)

        now_clock = [1000.0]
        cache = BoundedTTLCache(max_entries=50, ttl_seconds=60.0, stale_ttl_seconds=300.0, clock=lambda: now_clock[0])
        fail_om = [False]

        def toggle_om_handler(req: httpx.Request) -> httpx.Response:
            if fail_om[0]:
                raise httpx.ReadTimeout("timeout", request=req)
            return short_om_handler(req)

        om_client = httpx.AsyncClient(transport=httpx.MockTransport(toggle_om_handler))
        routing_svc = JourneyRoutingService(
            routing_provider=OpenRouteServiceClient(api_key="k", http_client=ors_client),
            boundary_validator=SriLankaBoundaryValidator(),
            checkpoint_generator=CheckpointGenerator(),
        )
        explorer_cli = OpenMeteoExplorerClient(http_client=om_client, cache=cache)
        svc = JourneyWeatherService(routing_service=routing_svc, explorer_client=explorer_cli)

        ref = datetime(2026, 12, 5, 10, 0, tzinfo=COLOMBO_TZ)
        rep1 = await svc.generate_journey_report(
            origin=(6.9271, 79.8612, "Colombo"),
            destination=(7.2906, 80.6337, "Kandy"),
            departure_time="2026-12-05T10:00:00+05:30",
            reference_time=ref,
        )
        # Origin is available, destination (12:10) is outside 1-hour horizon -> unavailable
        assert rep1["checkpoints"][0]["forecast_availability_status"] == "available"
        assert rep1["checkpoints"][-1]["forecast_availability_status"] == "unavailable"
        assert rep1["journey_summary"]["checkpoints_unavailable"] >= 1

        # Advance past fresh TTL into stale window + trigger upstream timeout -> stale recovery
        now_clock[0] = 1080.0
        fail_om[0] = True
        rep2 = await svc.generate_journey_report(
            origin=(6.9271, 79.8612, "Colombo"),
            destination=(7.2906, 80.6337, "Kandy"),
            departure_time="2026-12-05T10:00:00+05:30",
            reference_time=ref,
        )
        assert rep2["checkpoints"][0]["forecast_availability_status"] == "stale"
        assert rep2["checkpoints"][0]["cache"]["is_stale"] is True
        assert rep2["journey_summary"]["checkpoints_stale"] >= 1

    @pytest.mark.anyio
    async def test_total_weather_timeout_without_cache_returns_honest_unavailable_report(self):
        ors_client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=_synthetic_colombo_kandy_ors_geojson()))
        )
        om_client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: (_ for _ in ()).throw(httpx.ReadTimeout("timeout", request=r)))
        )
        svc = JourneyWeatherService(
            routing_service=JourneyRoutingService(
                routing_provider=OpenRouteServiceClient(api_key="k", http_client=ors_client),
                boundary_validator=SriLankaBoundaryValidator(),
                checkpoint_generator=CheckpointGenerator(),
            ),
            explorer_client=OpenMeteoExplorerClient(http_client=om_client),
        )
        ref = datetime(2026, 12, 5, 10, 0, tzinfo=COLOMBO_TZ)
        rep = await svc.generate_journey_report(
            origin=(6.9271, 79.8612, "Colombo"),
            destination=(7.2906, 80.6337, "Kandy"),
            departure_time="2026-12-05T10:00:00+05:30",
            reference_time=ref,
        )
        assert rep["journey_overview"]["total_distance_km"] == 97.2
        assert rep["journey_summary"]["checkpoints_with_forecast"] == 0
        assert rep["journey_summary"]["checkpoints_unavailable"] == len(rep["checkpoints"])


class TestJourneyReportAPIEndpoint:
    def test_post_journey_report_endpoint_and_errors(self, monkeypatch):
        ors_client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=_synthetic_colombo_kandy_ors_geojson()))
        )

        def om_handler(req: httpx.Request) -> httpx.Response:
            lats = req.url.params.get("latitude", "").split(",")
            lons = req.url.params.get("longitude", "").split(",")
            now_dt = datetime.now(COLOMBO_TZ)
            items = [
                _synthetic_open_meteo_batch_item(
                    float(la), float(lo), start_hour=now_dt.hour, hours=8, base_date=now_dt
                )
                for la, lo in zip(lats, lons)
            ]
            return httpx.Response(200, json=items)

        om_client = httpx.AsyncClient(transport=httpx.MockTransport(om_handler))
        test_routing = JourneyRoutingService(
            routing_provider=OpenRouteServiceClient(api_key="k", http_client=ors_client),
            boundary_validator=SriLankaBoundaryValidator(),
            checkpoint_generator=CheckpointGenerator(),
        )
        test_weather = JourneyWeatherService(
            routing_service=test_routing,
            explorer_client=OpenMeteoExplorerClient(http_client=om_client),
        )
        monkeypatch.setattr(journey_routes, "journey_routing_service", test_routing)
        monkeypatch.setattr(journey_routes, "journey_weather_service", test_weather)

        client = TestClient(app)
        resp = client.post(
            "/api/v1/journey/report",
            json={
                "origin": {"latitude": 6.9271, "longitude": 79.8612, "name": "Colombo"},
                "destination": {"latitude": 7.2906, "longitude": 80.6337, "name": "Kandy"},
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["journey_overview"]["timezone"] == "Asia/Colombo"
        assert body["journey_summary"]["checkpoints_with_forecast"] == len(body["checkpoints"])

        # Past departure > 1h rejected (400)
        resp_past = client.post(
            "/api/v1/journey/report",
            json={
                "origin": {"latitude": 6.9271, "longitude": 79.8612},
                "destination": {"latitude": 7.2906, "longitude": 80.6337},
                "departure_time": "2020-01-01T10:00:00+05:30",
            },
        )
        assert resp_past.status_code == 400
