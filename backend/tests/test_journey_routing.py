"""
ClimateGuard AI - Journey Weather Phase 1 Tests (Road Routing & Checkpoints)
Tests OpenRouteServiceClient, CheckpointGenerator, JourneyRoutingService,
and POST /api/v1/journey/route using realistic synthetic route fixtures.
All external HTTP calls are mocked via httpx.MockTransport.
"""

from __future__ import annotations

from datetime import datetime, timezone
import httpx
import pytest
from fastapi.testclient import TestClient

from backend.src.api.main import app
from backend.src.api.v1 import journey_routes
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.data.openrouteservice_client import OpenRouteServiceClient
from backend.src.data.routing_provider import (
    RouteNotFoundError,
    RoutingAuthError,
    RoutingConfigError,
    RoutingRateLimitError,
    RoutingUpstreamError,
)
from backend.src.data.ttl_cache import BoundedTTLCache
from backend.src.gis.sri_lanka_boundary_validator import SriLankaBoundaryValidator
from backend.src.services.checkpoint_generator import CheckpointGenerator
from backend.src.services.journey_routing_service import JourneyRoutingService


def _synthetic_colombo_kandy_ors_geojson() -> dict:
    """
    Synthetic test fixture approximating a Colombo -> Kegalle -> Kandy road route
    with 2 segments and non-uniform step speeds (urban exit, highway, hill climb).
    """
    # 7 vertices from Colombo (6.9271, 79.8612) to Kandy (7.2906, 80.6337)
    coords = [
        [79.8612, 6.9271],  # 0: Colombo
        [79.9600, 6.9800],  # 1: Kadawatha (~12.4 km)
        [80.1500, 7.0800],  # 2: Warakapola (~23.8 km)
        [80.3464, 7.2513],  # 3: Kegalle stop (~28.9 km)
        [80.4800, 7.2600],  # 4: Mawanella (~14.8 km)
        [80.5600, 7.2750],  # 5: Kadugannawa (~9.0 km)
        [80.6337, 7.2906],  # 6: Kandy (~8.3 km)
    ]
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "summary": {"distance": 97200.0, "duration": 7800.0},
                    "segments": [
                        {
                            "distance": 65100.0,
                            "duration": 4500.0,
                            "steps": [
                                {
                                    "distance": 12400.0,
                                    "duration": 1500.0,  # slow urban exit (~30 km/h)
                                    "instruction": "Synthetic: Head NE out of Colombo",
                                    "way_points": [0, 1],
                                },
                                {
                                    "distance": 52700.0,
                                    "duration": 3000.0,  # faster A1 highway (~63 km/h)
                                    "instruction": "Synthetic: Continue along A1 to Kegalle",
                                    "way_points": [1, 3],
                                },
                            ],
                        },
                        {
                            "distance": 32100.0,
                            "duration": 3300.0,
                            "steps": [
                                {
                                    "distance": 14800.0,
                                    "duration": 1200.0,
                                    "instruction": "Synthetic: Continue to Mawanella",
                                    "way_points": [3, 4],
                                },
                                {
                                    "distance": 17300.0,
                                    "duration": 2100.0,  # slower hill climb (~30 km/h)
                                    "instruction": "Synthetic: Ascend Kadugannawa pass to Kandy",
                                    "way_points": [4, 6],
                                },
                            ],
                        },
                    ],
                },
                "geometry": {"type": "LineString", "coordinates": coords},
            }
        ],
    }


def _synthetic_long_route_ors_geojson(num_vertices: int = 80) -> dict:
    """Synthetic 450 km north-south Sri Lanka route fixture to test max_checkpoints=15 cap."""
    coords = []
    # From Dondra (5.95, 80.59) northwards to Point Pedro (9.80, 80.23)
    for i in range(num_vertices):
        frac = i / (num_vertices - 1)
        lat = 5.95 + frac * (9.80 - 5.95)
        lon = 80.59 + frac * (80.23 - 80.59)
        coords.append([round(lon, 5), round(lat, 5)])
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "summary": {"distance": 430000.0, "duration": 32400.0},
                    "segments": [
                        {
                            "distance": 430000.0,
                            "duration": 32400.0,
                            "steps": [
                                {
                                    "distance": 430000.0,
                                    "duration": 32400.0,
                                    "instruction": "Synthetic long route",
                                    "way_points": [0, num_vertices - 1],
                                }
                            ],
                        }
                    ],
                },
                "geometry": {"type": "LineString", "coordinates": coords},
            }
        ],
    }


class TestOpenRouteServiceClient:
    @pytest.mark.anyio
    async def test_successful_route_and_6h_cache_hit_and_expiration(self):
        calls = [0]
        now = [1000.0]
        cache = BoundedTTLCache(max_entries=10, ttl_seconds=21600.0, clock=lambda: now[0])

        def handler(req: httpx.Request) -> httpx.Response:
            calls[0] += 1
            assert req.headers.get("Authorization") == "test-ors-key"
            return httpx.Response(200, json=_synthetic_colombo_kandy_ors_geojson())

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as hc:
            client = OpenRouteServiceClient(api_key="test-ors-key", cache=cache, http_client=hc)
            r1 = await client.calculate_route([(6.9271, 79.8612), (7.2513, 80.3464), (7.2906, 80.6337)])
            r2 = await client.calculate_route([(6.9271, 79.8612), (7.2513, 80.3464), (7.2906, 80.6337)])
            assert calls[0] == 1
            assert r1.is_cached is False
            assert r2.is_cached is True
            assert r2.retrieval_timestamp == r1.retrieval_timestamp
            assert len(r1.segments) == 2
            assert r1.segments[0].steps[0].way_points == (0, 1)

            # Advance beyond 6h (21600s) -> cache expires and re-fetches
            now[0] += 21605.0
            r3 = await client.calculate_route([(6.9271, 79.8612), (7.2513, 80.3464), (7.2906, 80.6337)])
            assert calls[0] == 2
            assert r3.is_cached is False

    @pytest.mark.anyio
    async def test_auth_rate_limit_no_retry_and_upstream_retry(self):
        # Missing key -> RoutingConfigError
        client_no_key = OpenRouteServiceClient(api_key="")
        with pytest.raises(RoutingConfigError):
            await client_no_key.calculate_route([(6.9271, 79.8612), (7.2906, 80.6337)])

        # 401 -> no retry, no cache
        auth_calls = [0]
        def h401(req):
            auth_calls[0] += 1
            return httpx.Response(401, json={"error": "Unauthorized"})
        async with httpx.AsyncClient(transport=httpx.MockTransport(h401)) as hc:
            c = OpenRouteServiceClient(api_key="bad-key", http_client=hc)
            with pytest.raises(RoutingAuthError):
                await c.calculate_route([(6.9271, 79.8612), (7.2906, 80.6337)])
            assert auth_calls[0] == 1
            assert c.cache.size() == 0

        # 429 -> no retry, no cache
        rl_calls = [0]
        def h429(req):
            rl_calls[0] += 1
            return httpx.Response(429, json={"error": "Rate limit"})
        async with httpx.AsyncClient(transport=httpx.MockTransport(h429)) as hc:
            c = OpenRouteServiceClient(api_key="k", http_client=hc)
            with pytest.raises(RoutingRateLimitError):
                await c.calculate_route([(6.9271, 79.8612), (7.2906, 80.6337)])
            assert rl_calls[0] == 1
            assert c.cache.size() == 0

        # 500 -> retried once (2 attempts), then RoutingUpstreamError, no cache
        s500_calls = [0]
        def h500(req):
            s500_calls[0] += 1
            return httpx.Response(500, json={"error": "Internal"})
        async with httpx.AsyncClient(transport=httpx.MockTransport(h500)) as hc:
            c = OpenRouteServiceClient(api_key="k", http_client=hc)
            with pytest.raises(RoutingUpstreamError):
                await c.calculate_route([(6.9271, 79.8612), (7.2906, 80.6337)])
            assert s500_calls[0] == 2
            assert c.cache.size() == 0

        # Timeout -> retried once, then RoutingUpstreamError
        to_calls = [0]
        def hto(req):
            to_calls[0] += 1
            raise httpx.ReadTimeout("timeout", request=req)
        async with httpx.AsyncClient(transport=httpx.MockTransport(hto)) as hc:
            c = OpenRouteServiceClient(api_key="k", http_client=hc)
            with pytest.raises(RoutingUpstreamError):
                await c.calculate_route([(6.9271, 79.8612), (7.2906, 80.6337)])
            assert to_calls[0] == 2

    @pytest.mark.anyio
    async def test_geometry_validation_rejects_malformed_payload(self):
        bad_payload = {
            "type": "FeatureCollection",
            "features": [{"type": "Feature", "properties": {}, "geometry": {"type": "Point", "coordinates": [79.8, 6.9]}}],
        }
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=bad_payload))) as hc:
            c = OpenRouteServiceClient(api_key="k", http_client=hc)
            with pytest.raises(RoutingUpstreamError):
                await c.calculate_route([(6.9271, 79.8612), (7.2906, 80.6337)])

        empty_payload = {"type": "FeatureCollection", "features": []}
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=empty_payload))) as hc:
            c = OpenRouteServiceClient(api_key="k", http_client=hc)
            with pytest.raises(RouteNotFoundError):
                await c.calculate_route([(6.9271, 79.8612), (7.2906, 80.6337)])


class TestCheckpointGenerator:
    @pytest.mark.anyio
    async def test_step_duration_stops_ordering_and_colombo_tz(self):
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=_synthetic_colombo_kandy_ors_geojson()))
        ) as hc:
            client = OpenRouteServiceClient(api_key="k", http_client=hc)
            route = await client.calculate_route([(6.9271, 79.8612), (7.2513, 80.3464), (7.2906, 80.6337)])

        # Pass UTC departure time -> must normalize to +05:30 Asia/Colombo
        dep_utc = datetime(2026, 12, 5, 4, 30, tzinfo=timezone.utc)  # 10:00 +05:30
        gen = CheckpointGenerator()
        cps = gen.generate(
            route=route,
            departure_time=dep_utc,
            origin_label="Colombo",
            destination_label="Kandy",
            stops=[(7.2513, 80.3464, "Kegalle")],
        )

        assert cps[0].checkpoint_type == "origin"
        assert cps[0].label == "Colombo"
        assert cps[0].estimated_arrival_timestamp == "2026-12-05T10:00:00+05:30"
        assert cps[-1].checkpoint_type == "destination"
        assert cps[-1].label == "Kandy"
        assert any(cp.checkpoint_type == "stop" and cp.label == "Kegalle" for cp in cps)

        # Monotonic distance & time, +05:30 timezone, no duplicates closer than 2km
        for i in range(1, len(cps)):
            assert cps[i].distance_from_origin_km >= cps[i - 1].distance_from_origin_km + 2.0
            assert cps[i].estimated_elapsed_minutes > cps[i - 1].estimated_elapsed_minutes
            assert cps[i].estimated_arrival_timestamp.endswith("+05:30")

        # Total duration matches sum of step durations (7800s = 130.0 min)
        assert cps[-1].estimated_elapsed_minutes == 130.0
        assert cps[-1].estimated_arrival_timestamp == "2026-12-05T12:10:00+05:30"

    @pytest.mark.anyio
    async def test_max_checkpoints_cap_on_long_route(self):
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=_synthetic_long_route_ors_geojson()))
        ) as hc:
            client = OpenRouteServiceClient(api_key="k", http_client=hc)
            route = await client.calculate_route([(5.95, 80.59), (9.80, 80.23)])

        gen = CheckpointGenerator()
        cps = gen.generate(route=route, departure_time=datetime(2026, 12, 5, 6, 0, tzinfo=COLOMBO_TZ))
        assert len(cps) <= 15
        assert cps[0].checkpoint_type == "origin"
        assert cps[-1].checkpoint_type == "destination"
        assert [c.checkpoint_index for c in cps] == list(range(len(cps)))


class TestJourneyRouteAPIEndpoint:
    def test_post_journey_route_success_and_rejections(self, monkeypatch):
        async_client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=_synthetic_colombo_kandy_ors_geojson()))
        )
        test_service = JourneyRoutingService(
            routing_provider=OpenRouteServiceClient(api_key="test-key", http_client=async_client),
            boundary_validator=SriLankaBoundaryValidator(),
            checkpoint_generator=CheckpointGenerator(),
        )
        monkeypatch.setattr(journey_routes, "journey_routing_service", test_service)

        client = TestClient(app)

        # 1. Valid Sri Lanka route with intermediate stop
        resp = client.post(
            "/api/v1/journey/route",
            json={
                "origin": {"latitude": 6.9271, "longitude": 79.8612, "name": "Colombo"},
                "destination": {"latitude": 7.2906, "longitude": 80.6337, "name": "Kandy"},
                "stops": [{"latitude": 7.2513, "longitude": 80.3464, "name": "Kegalle"}],
                "departure_time": "2026-12-05T10:00:00+05:30",
                "travel_mode": "driving",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["timezone"] == "Asia/Colombo"
        assert data["route_geometry"]["type"] == "LineString"
        assert data["checkpoint_count"] == len(data["checkpoints"])
        assert data["checkpoint_count"] <= 15
        assert data["checkpoints"][0]["label"] == "Colombo"
        assert data["checkpoints"][-1]["label"] == "Kandy"
        assert isinstance(data["route_segments"], list)
        assert len(data["route_segments"]) == 2
        assert data["route_segments"][0]["from_label"] == "Colombo"
        assert data["route_segments"][0]["to_label"] == "Kegalle"
        assert data["route_segments"][1]["from_label"] == "Kegalle"
        assert data["route_segments"][1]["to_label"] == "Kandy"

        # 1b. More than 5 intermediate stops (7 stops) is supported
        many_stops = [
            {"latitude": 6.95 + i * 0.04, "longitude": 79.9 + i * 0.08, "name": f"Stop {i + 1}"}
            for i in range(7)
        ]
        resp_many = client.post(
            "/api/v1/journey/route",
            json={
                "origin": {"latitude": 6.9271, "longitude": 79.8612, "name": "Colombo"},
                "destination": {"latitude": 7.2906, "longitude": 80.6337, "name": "Kandy"},
                "stops": many_stops,
                "departure_time": "2026-12-05T10:00:00+05:30",
                "travel_mode": "driving",
            },
        )
        assert resp_many.status_code == 200
        assert len(resp_many.json()["stops"]) == 7

        # 1c. Exceeding 20 intermediate stops is rejected (422)
        too_many_stops = [
            {"latitude": 7.0, "longitude": 80.0, "name": f"S{i}"}
            for i in range(21)
        ]
        resp_too_many = client.post(
            "/api/v1/journey/route",
            json={
                "origin": {"latitude": 6.9271, "longitude": 79.8612},
                "destination": {"latitude": 7.2906, "longitude": 80.6337},
                "stops": too_many_stops,
            },
        )
        assert resp_too_many.status_code == 422

        # 2. Out-of-Sri-Lanka / ocean waypoint rejected (400)
        resp_ocean = client.post(
            "/api/v1/journey/route",
            json={
                "origin": {"latitude": 6.0, "longitude": 79.0, "name": "Ocean"},
                "destination": {"latitude": 7.2906, "longitude": 80.6337, "name": "Kandy"},
            },
        )
        assert resp_ocean.status_code == 400

        # 3. Invalid WGS84 coordinates rejected (422)
        resp_invalid = client.post(
            "/api/v1/journey/route",
            json={
                "origin": {"latitude": 120.0, "longitude": 79.86},
                "destination": {"latitude": 7.2906, "longitude": 80.6337},
            },
        )
        assert resp_invalid.status_code == 422
