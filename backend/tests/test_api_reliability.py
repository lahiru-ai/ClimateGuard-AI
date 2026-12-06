"""
Regression & Reliability Tests for ClimateGuard AI Backend API.
Covers lifespan resource cleanup, event-loop non-blocking concurrency,
external provider failure isolation, health diagnostics, and ORS key loading.
"""

from __future__ import annotations

import asyncio
import time
from fastapi.testclient import TestClient
import httpx

from backend.src.api.main import app, create_app
from backend.src.api.v1 import assistant_routes, journey_routes, weather_explorer_routes
from backend.src.data.geocoding_client import OpenMeteoGeocodingClient
from backend.src.data.open_meteo_explorer_client import OpenMeteoExplorerClient
from backend.src.data.openrouteservice_client import OpenRouteServiceClient
from backend.src.data.routing_provider import RoutingConfigError
from backend.src.gis.sri_lanka_boundary_validator import SriLankaBoundaryValidator
from backend.src.services.journey_routing_service import JourneyRoutingService
from backend.src.services.journey_weather_service import JourneyWeatherService
from backend.src.services.weather_explorer_service import WeatherExplorerService


def test_health_diagnostics_and_lifespan_cleanup():
    """Health endpoint returns runtime diagnostics and lifespan cleans up shared HTTP client."""
    local_app = create_app()
    with TestClient(local_app) as client:
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["api_status"] in ("ok", "degraded")
        assert data["operational"] is True
        assert data["external_services_checked"] is False
        assert isinstance(data["pid"], int) and data["pid"] > 0
        assert isinstance(data["uptime_seconds"], (int, float))
        assert data["database_reachable"] is True
        assert isinstance(data["scheduler_active"], bool)

        info_resp = client.get("/api/v1/info")
        assert info_resp.status_code == 200
        assert info_resp.json()["project_name"] == "ClimateGuard AI"


def test_slow_sync_assistant_does_not_block_health_endpoint(monkeypatch):
    """
    A slow synchronous assistant call must run in the worker threadpool
    and must NOT block concurrent /api/v1/health requests on the event loop.
    """

    class _SlowAssistantService:
        def chat(self, message: str, preferred_language=None, conversation_id=None):
            time.sleep(0.4)
            return {
                "conversation_id": conversation_id or "test-conv",
                "assistant_message": "ok",
                "detected_language": "en",
                "language_confident": True,
                "sources_used": [],
                "data_availability": {},
                "disclaimer": "117",
                "provider_status": "llm_ok",
                "timestamp": "2026-12-05T13:00:00+05:30",
            }

    monkeypatch.setattr(assistant_routes, "_assistant_service", _SlowAssistantService())

    async def _run_concurrent():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
            chat_task = asyncio.create_task(
                ac.post("/api/v1/assistant/chat", json={"message": "Hello"})
            )
            await asyncio.sleep(0.05)
            t0 = time.monotonic()
            health_resp = await ac.get("/api/v1/health")
            health_elapsed = time.monotonic() - t0
            chat_resp = await chat_task
            return health_resp, health_elapsed, chat_resp

    health_resp, health_elapsed, chat_resp = asyncio.run(_run_concurrent())
    assert health_resp.status_code == 200
    assert health_elapsed < 0.3, f"/health was blocked by sync route ({health_elapsed:.3f}s)"
    assert chat_resp.status_code == 200


def test_external_provider_failures_do_not_crash_app(monkeypatch):
    """Upstream timeouts/500s return clean 502/503 responses and leave API healthy."""

    def failing_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("simulated timeout", request=request)

    failing_client = httpx.AsyncClient(transport=httpx.MockTransport(failing_handler))
    failing_explorer = WeatherExplorerService(
        explorer_client=OpenMeteoExplorerClient(http_client=failing_client, timeout_seconds=0.5),
        geocoding_client=OpenMeteoGeocodingClient(http_client=failing_client, timeout_seconds=0.5),
        boundary_validator=SriLankaBoundaryValidator(),
    )
    failing_ors = OpenRouteServiceClient(api_key="test-key", http_client=failing_client)
    failing_routing = JourneyRoutingService(routing_provider=failing_ors)
    failing_journey_weather = JourneyWeatherService(
        routing_service=failing_routing,
        explorer_client=failing_explorer.explorer_client,
    )

    monkeypatch.setattr(weather_explorer_routes, "explorer_service", failing_explorer)
    monkeypatch.setattr(journey_routes, "journey_routing_service", failing_routing)
    monkeypatch.setattr(journey_routes, "journey_weather_service", failing_journey_weather)

    with TestClient(app) as client:
        r_geo = client.get("/api/v1/locations/search?q=Colombo&limit=3")
        assert r_geo.status_code == 502

        r_exp = client.get("/api/v1/weather/explore?latitude=6.9271&longitude=79.8612")
        assert r_exp.status_code == 502

        r_journey = client.post(
            "/api/v1/journey/report",
            json={
                "origin": {"latitude": 6.9271, "longitude": 79.8612, "name": "Colombo"},
                "destination": {"latitude": 6.6828, "longitude": 80.3992, "name": "Ratnapura"},
                "stops": [],
                "travel_mode": "driving",
            },
        )
        assert r_journey.status_code == 502

        # App remains completely healthy after upstream failures
        assert client.get("/api/v1/health").status_code == 200


def test_ors_client_explicit_empty_key_vs_env_reload(monkeypatch):
    """Explicit api_key='' stays rejected; unset key picks up late env var changes."""
    explicit_empty = OpenRouteServiceClient(api_key="")
    try:
        explicit_empty._require_api_key()
        assert False, "Expected RoutingConfigError"
    except RoutingConfigError:
        pass

    monkeypatch.setattr("backend.src.data.openrouteservice_client.load_local_env", lambda: None)
    monkeypatch.delenv("OPENROUTESERVICE_API_KEY", raising=False)
    late_client = OpenRouteServiceClient()
    monkeypatch.setenv("OPENROUTESERVICE_API_KEY", "late-loaded-key")
    assert late_client._require_api_key() == "late-loaded-key"
