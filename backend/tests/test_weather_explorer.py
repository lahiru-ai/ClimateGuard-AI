"""
ClimateGuard AI - Stage 1 Weather Explorer Backend Tests
Tests coordinate-based Open-Meteo Explorer, Geocoding, Sri Lanka Boundary Validation,
Bounded TTL Cache, FastAPI endpoints, and error/null-handling safeguards.
All external HTTP calls are mocked via httpx.MockTransport.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import json
from pathlib import Path
import pytest
import httpx
from fastapi.testclient import TestClient

from backend.src.api.main import app
from backend.src.api.v1 import weather_explorer_routes
from backend.src.data.geocoding_client import (
    GeocodingUpstreamError,
    OpenMeteoGeocodingClient,
)
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.data.open_meteo_explorer_client import (
    ExplorerRateLimitError,
    ExplorerUpstreamError,
    OpenMeteoExplorerClient,
)
from backend.src.data.ttl_cache import BoundedTTLCache, snap_coordinates_to_grid
from backend.src.gis.sri_lanka_boundary_validator import SriLankaBoundaryValidator
from backend.src.services.weather_explorer_service import WeatherExplorerService


def _build_mock_open_meteo_payload(
    lat: float = 7.25,
    lon: float = 80.65,
    hours: int = 30,
    null_precip_indices: tuple[int, ...] = (),
    null_uv_indices: tuple[int, ...] = (),
    utc_z_timestamps: bool = False,
    start_dt: datetime | None = None,
) -> dict:
    # Default to 2026-12-05T10:00+05:30 unless caller supplies a custom start_dt
    anchor = (start_dt or datetime(2026, 12, 5, 10, 0, tzinfo=COLOMBO_TZ)).astimezone(COLOMBO_TZ)
    times = []
    for i in range(hours):
        slot_dt = anchor + timedelta(hours=i)
        if utc_z_timestamps:
            utc_dt = slot_dt.astimezone(datetime.fromisoformat("2026-01-01T00:00:00+00:00").tzinfo)
            times.append(utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ"))
        else:
            times.append(slot_dt.strftime("%Y-%m-%dT%H:%M"))

    def seq(val: float, null_idx: tuple[int, ...] = ()) -> list:
        return [None if i in null_idx else round(val + i * 0.1, 2) for i in range(hours)]

    return {
        "latitude": lat,
        "longitude": lon,
        "elevation": 480.0,
        "generationtime_ms": 0.42,
        "timezone": "Asia/Colombo",
        "hourly_units": {
            "time": "iso8601",
            "temperature_2m": "°C",
            "precipitation": "mm",
            "rain": "mm",
        },
        "hourly": {
            "time": times,
            "temperature_2m": seq(25.0),
            "apparent_temperature": seq(27.5),
            "relative_humidity_2m": [78 for _ in range(hours)],
            "precipitation": seq(1.2, null_precip_indices),
            "rain": seq(1.0, null_precip_indices),
            "precipitation_probability": [None if i in null_precip_indices else 55 for i in range(hours)],
            "weather_code": [61 if i % 2 == 0 else 2 for i in range(hours)],
            "wind_speed_10m": seq(10.0),
            "wind_direction_10m": [220 for _ in range(hours)],
            "wind_gusts_10m": seq(18.0),
            "cloud_cover": [65 for _ in range(hours)],
            "visibility": [16000 for _ in range(hours)],
            "uv_index": seq(4.0, null_uv_indices),
        },
    }


class TestSriLankaBoundaryValidator:
    def test_valid_sri_lanka_land_coordinates(self):
        validator = SriLankaBoundaryValidator()
        for lat, lon in [(6.9271, 79.8612), (7.2906, 80.6337), (9.6615, 80.0255), (6.0535, 80.2210)]:
            res = validator.validate(lat, lon)
            assert res.is_valid is True, f"Expected ({lat}, {lon}) to be valid in Sri Lanka: {res}"

    def test_rejects_ocean_and_out_of_country_coordinates(self):
        validator = SriLankaBoundaryValidator()
        # Southwest Indian Ocean, East Bay of Bengal, Gulf of Mannar, Chennai India
        for lat, lon in [(6.0, 79.0), (7.0, 82.5), (9.4, 79.2), (13.0827, 80.2707), (5.5, 80.5)]:
            res = validator.validate(lat, lon)
            assert res.is_valid is False, f"Expected ({lat}, {lon}) to be rejected: {res}"

    def test_simplified_boundary_used_when_raw_missing_and_fallback_when_both_missing(self, tmp_path: Path):
        missing_raw = tmp_path / "nonexistent_admin0.geojson"
        # 1. Simplified packaged boundary mode
        simp_validator = SriLankaBoundaryValidator(admin0_path=missing_raw)
        for lat, lon in [(9.8167, 80.2333), (5.9260, 80.5910), (9.5150, 79.6850), (6.0260, 80.2170)]:
            res = simp_validator.validate(lat, lon)
            assert res.is_valid is True
            assert res.is_verified_boundary is True
            assert res.validation_method == "admin0_simplified_multipolygon"

        # 2. Last-resort fallback when both raw and simplified are absent
        missing_simp = tmp_path / "nonexistent_simplified.geojson"
        validator = SriLankaBoundaryValidator(admin0_path=missing_raw, simplified_path=missing_simp)
        kandy = validator.validate(7.2906, 80.6337)
        ocean = validator.validate(6.0, 79.0)
        assert kandy.is_valid is True
        assert kandy.is_verified_boundary is False
        assert kandy.validation_method == "conservative_coastal_polygon_fallback"
        assert kandy.limitation is not None
        assert ocean.is_valid is False

    def test_invalid_wgs84_raises_value_error(self):
        validator = SriLankaBoundaryValidator()
        with pytest.raises(ValueError):
            validator.validate(95.0, 80.0)
        with pytest.raises(ValueError):
            validator.validate(7.0, 200.0)
        with pytest.raises(ValueError):
            validator.validate(float("nan"), 80.0)


class TestBoundedTTLCache:
    def test_cache_hit_expiration_and_lru_eviction(self):
        now = [1000.0]
        cache: BoundedTTLCache[str, str] = BoundedTTLCache(
            max_entries=2,
            ttl_seconds=60.0,
            stale_ttl_seconds=120.0,
            clock=lambda: now[0],
        )
        cache.set("a", "val_a", retrieved_at="2026-12-05T10:00:00+05:30")
        cache.set("b", "val_b", retrieved_at="2026-12-05T10:01:00+05:30")

        hit_a = cache.get("a")
        assert hit_a.hit is True
        assert hit_a.value == "val_a"
        assert hit_a.retrieved_at == "2026-12-05T10:00:00+05:30"

        # Adding "c" evicts LRU ("b", since "a" was just accessed)
        cache.set("c", "val_c", retrieved_at="2026-12-05T10:02:00+05:30")
        assert cache.size() == 2
        assert cache.get("b").hit is False
        assert cache.get("a").hit is True

        # Advance past fresh TTL (60s) into stale window (60s..180s)
        now[0] = 1070.0
        assert cache.get("a", allow_stale=False).hit is False
        stale_a = cache.get("a", allow_stale=True)
        assert stale_a.hit is True
        assert stale_a.is_stale is True
        assert stale_a.retrieved_at == "2026-12-05T10:00:00+05:30"

        # Advance past stale window
        now[0] = 1200.0
        assert cache.get("a", allow_stale=True).hit is False

    def test_grid_snapping_and_rejects_none(self):
        assert snap_coordinates_to_grid(7.2906, 80.6337, 0.05) == (7.3, 80.65)
        cache: BoundedTTLCache[str, str] = BoundedTTLCache()
        with pytest.raises(ValueError):
            cache.set("k", None)  # type: ignore[arg-type]


class TestOpenMeteoExplorerAndGeocodingClients:
    @pytest.mark.anyio
    async def test_24h_forecast_null_preservation_and_timezone_conversion(self):
        payload = _build_mock_open_meteo_payload(
            hours=26,
            null_precip_indices=(0, 3),
            null_uv_indices=(1,),
            utc_z_timestamps=True,
        )
        transport = httpx.MockTransport(lambda req: httpx.Response(200, json=payload))
        async with httpx.AsyncClient(transport=transport) as http_client:
            client = OpenMeteoExplorerClient(http_client=http_client)
            ref = datetime(2026, 12, 5, 10, 15, tzinfo=COLOMBO_TZ)
            bundle = await client.fetch_point_forecast(7.2906, 80.6337, forecast_hours=24, reference_time=ref)

        assert len(bundle.hourly_forecast) == 24
        assert bundle.timezone == "Asia/Colombo"
        assert bundle.hourly_forecast[0].timestamp.endswith("+05:30")
        # Null precipitation must remain None, never 0.0
        assert bundle.hourly_forecast[0].precipitation_mm is None
        assert bundle.hourly_forecast[0].rain_mm is None
        assert bundle.hourly_forecast[1].uv_index is None
        # Rain and precipitation are kept distinct
        assert bundle.hourly_forecast[2].precipitation_mm != bundle.hourly_forecast[2].rain_mm

    @pytest.mark.anyio
    async def test_multi_point_batching_deduplicates_grid_cells(self):
        call_count = [0]

        def handler(req: httpx.Request) -> httpx.Response:
            call_count[0] += 1
            return httpx.Response(
                200,
                json=[_build_mock_open_meteo_payload(7.3, 80.65), _build_mock_open_meteo_payload(6.95, 79.85)],
            )

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as http_client:
            client = OpenMeteoExplorerClient(http_client=http_client)
            ref = datetime(2026, 12, 5, 10, 0, tzinfo=COLOMBO_TZ)
            # First two coords snap to same 0.05 deg grid; third snaps to Colombo
            bundles = await client.fetch_multi_point_forecasts(
                [(7.2906, 80.6337), (7.2950, 80.6400), (6.9271, 79.8612)],
                forecast_hours=24,
                reference_time=ref,
            )
        assert call_count[0] == 1
        assert len(bundles) == 3

    @pytest.mark.anyio
    async def test_timeout_rate_limit_and_no_error_caching(self):
        def timeout_handler(req: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("timed out", request=req)

        async with httpx.AsyncClient(transport=httpx.MockTransport(timeout_handler)) as hc:
            client = OpenMeteoExplorerClient(http_client=hc)
            with pytest.raises(ExplorerUpstreamError):
                await client.fetch_point_forecast(7.2906, 80.6337)
            assert client.cache.size() == 0

        def rate_limit_handler(req: httpx.Request) -> httpx.Response:
            return httpx.Response(429, json={"error": True})

        async with httpx.AsyncClient(transport=httpx.MockTransport(rate_limit_handler)) as hc:
            client = OpenMeteoExplorerClient(http_client=hc)
            with pytest.raises(ExplorerRateLimitError):
                await client.fetch_point_forecast(7.2906, 80.6337)
            assert client.cache.size() == 0

    @pytest.mark.anyio
    async def test_geocoding_ambiguous_results_and_cache(self):
        calls = [0]

        def geo_handler(req: httpx.Request) -> httpx.Response:
            calls[0] += 1
            assert req.url.params.get("countryCode") == "LK"
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": 1241622,
                            "name": "Kandy",
                            "latitude": 7.2906,
                            "longitude": 80.6337,
                            "country_code": "LK",
                            "country": "Sri Lanka",
                            "admin1": "Central Province",
                            "admin2": "Kandy",
                            "elevation": 465.0,
                            "population": 111701,
                            "timezone": "Asia/Colombo",
                        },
                        {
                            "id": 999999,
                            "name": "Kandy Road",
                            "latitude": 7.15,
                            "longitude": 80.10,
                            "country_code": "LK",
                            "country": "Sri Lanka",
                            "admin1": "Western Province",
                        },
                    ]
                },
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(geo_handler)) as hc:
            geo = OpenMeteoGeocodingClient(http_client=hc)
            res1 = await geo.search_locations("Kandy", limit=5)
            res2 = await geo.search_locations("kandy", limit=5)

        assert calls[0] == 1
        assert res1.count == 2
        assert res1.is_ambiguous is True
        assert res1.is_cached is False
        assert res2.is_cached is True
        assert res2.retrieval_timestamp == res1.retrieval_timestamp


class TestWeatherExplorerAPIEndpoints:
    def test_locations_search_and_explore_endpoints(self, monkeypatch):
        geo_payload = {
            "results": [
                {
                    "id": 1248991,
                    "name": "Colombo",
                    "latitude": 6.9355,
                    "longitude": 79.8487,
                    "country_code": "LK",
                    "country": "Sri Lanka",
                    "admin1": "Western Province",
                    "admin2": "Colombo",
                    "population": 648034,
                    "timezone": "Asia/Colombo",
                }
            ]
        }
        om_payload = _build_mock_open_meteo_payload(
            lat=6.95,
            lon=79.85,
            hours=28,
            null_precip_indices=(2,),
            start_dt=datetime.now(COLOMBO_TZ).replace(minute=0, second=0, microsecond=0),
        )

        def router_handler(req: httpx.Request) -> httpx.Response:
            if "geocoding-api" in str(req.url):
                return httpx.Response(200, json=geo_payload)
            return httpx.Response(200, json=om_payload)

        async_client = httpx.AsyncClient(transport=httpx.MockTransport(router_handler))
        test_service = WeatherExplorerService(
            explorer_client=OpenMeteoExplorerClient(http_client=async_client),
            geocoding_client=OpenMeteoGeocodingClient(http_client=async_client),
            boundary_validator=SriLankaBoundaryValidator(),
        )
        monkeypatch.setattr(weather_explorer_routes, "explorer_service", test_service)

        client = TestClient(app)

        # 1. Location search
        r_search = client.get("/api/v1/locations/search?q=Colombo&limit=5")
        assert r_search.status_code == 200
        s_data = r_search.json()
        assert s_data["country_code"] == "LK"
        assert s_data["count"] == 1
        assert s_data["results"][0]["name"] == "Colombo"

        # 2. Valid Sri Lanka coordinate explore (24h)
        r_exp = client.get("/api/v1/weather/explore?latitude=6.9271&longitude=79.8612&forecast_hours=24")
        assert r_exp.status_code == 200
        e_data = r_exp.json()
        assert e_data["timezone"] == "Asia/Colombo"
        assert e_data["forecast_hours_returned"] == 24
        assert e_data["provenance"]["is_physical_observation"] is False
        assert e_data["provenance"]["is_official_warning"] is False
        assert "Open-Meteo" in e_data["provenance"]["attribution"]
        assert e_data["availability_and_freshness"]["is_cached"] is False
        assert any(h["precipitation_mm"] is None for h in e_data["hourly_forecast"])

        # 3. Second call hits cache and preserves original retrieval_timestamp
        r_exp_cached = client.get("/api/v1/weather/explore?latitude=6.9271&longitude=79.8612&forecast_hours=24")
        assert r_exp_cached.status_code == 200
        c_data = r_exp_cached.json()
        assert c_data["availability_and_freshness"]["is_cached"] is True
        assert c_data["provenance"]["retrieval_timestamp"] == e_data["provenance"]["retrieval_timestamp"]

        # 4. Out-of-country / ocean rejection
        r_ocean = client.get("/api/v1/weather/explore?latitude=6.0&longitude=79.0")
        assert r_ocean.status_code == 400

        # 5. Invalid latitude
        r_invalid = client.get("/api/v1/weather/explore?latitude=120.0&longitude=80.0")
        assert r_invalid.status_code == 422
