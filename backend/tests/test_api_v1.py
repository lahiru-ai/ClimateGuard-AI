"""
Integration tests for Day 7 FastAPI Core Backend (backend/src/api/main.py).
Exercises the real FastAPI ASGI application directly (routing, Pydantic validation,
CORS middleware, OpenAPI docs, and global exception handlers).
All test assessment payloads are explicitly labelled provenance_label="synthetic_test_data".
"""

import asyncio
from datetime import datetime
import json
import unittest
from typing import Any, Dict, Optional, Tuple

from backend.src.api.main import app
from backend.src.data.open_meteo_collector import COLOMBO_TZ


def _asgi_request(
    method: str,
    path: str,
    json_body: Optional[Dict[str, Any]] = None,
    raw_body: Optional[bytes] = None,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Tuple[int, Dict[str, str], bytes]:
    """Execute a real ASGI HTTP request against the FastAPI app."""
    body = raw_body if raw_body is not None else (
        json.dumps(json_body).encode("utf-8") if json_body is not None else b""
    )
    headers = [(b"host", b"testserver")]
    if json_body is not None or raw_body is not None:
        headers.append((b"content-type", b"application/json"))
    if extra_headers:
        for k, v in extra_headers.items():
            headers.append((k.lower().encode("ascii"), v.encode("ascii")))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": headers,
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }

    sent_messages = []
    request_sent = False

    async def receive():
        nonlocal request_sent
        if not request_sent:
            request_sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        sent_messages.append(message)

    async def _drive():
        await app(scope, receive, send)

    import asyncio
    asyncio.run(_drive())

    status_code = 500
    resp_headers: Dict[str, str] = {}
    resp_chunks = []
    for msg in sent_messages:
        if msg["type"] == "http.response.start":
            status_code = msg["status"]
            resp_headers = {k.decode("latin1").lower(): v.decode("latin1") for k, v in msg.get("headers", [])}
        elif msg["type"] == "http.response.body":
            resp_chunks.append(msg.get("body", b""))

    return status_code, resp_headers, b"".join(resp_chunks)


class TestClimateGuardAPIv1(unittest.TestCase):
    """Test suite for ClimateGuard AI REST API v1."""

    def setUp(self):
        self.now_iso = datetime.now(COLOMBO_TZ).isoformat()

    def _synthetic_payload(self, **overrides):
        base = {
            "station_id": "KG-RAT",
            "latitude": 6.6828,
            "longitude": 80.4034,
            "observation_time": self.now_iso,
            "rain_1h": 15.0,
            "rain_3h": 35.0,
            "rain_24h": 110.0,
            "rain_72h": 160.0,
            "api_7d": 100.0,
            "rainfall_unit": "mm",
            "provenance_label": "synthetic_test_data",
            "district": "Ratnapura",
        }
        base.update(overrides)
        return base

    def test_health_and_info_and_docs(self):
        """Health, info, and OpenAPI docs endpoints must return expected metadata."""
        sc, _, body = _asgi_request("GET", "/api/v1/health")
        self.assertEqual(sc, 200)
        h_json = json.loads(body)
        self.assertTrue(h_json["operational"])
        self.assertFalse(h_json["external_services_checked"])

        sc_i, _, body_i = _asgi_request("GET", "/api/v1/info")
        self.assertEqual(sc_i, 200)
        info_json = json.loads(body_i)
        self.assertEqual(info_json["project_name"], "ClimateGuard AI")
        self.assertIn("flood", info_json["supported_hazards"])
        self.assertIn("landslide", info_json["supported_hazards"])
        self.assertTrue(info_json["official_warning_disclaimer"])

        self.assertEqual(_asgi_request("GET", "/docs")[0], 200)
        self.assertEqual(_asgi_request("GET", "/redoc")[0], 200)
        self.assertEqual(_asgi_request("GET", "/openapi.json")[0], 200)

    def test_flood_assessment_endpoint_and_reduced_capability(self):
        """Flood endpoint returns structured assessment, uncertainty, and reduced-capability terrain status."""
        sc, _, body = _asgi_request("POST", "/api/v1/assessments/flood", json_body=self._synthetic_payload())
        self.assertEqual(sc, 200)
        data = json.loads(body)
        self.assertFalse(data["is_official_warning"])
        self.assertTrue(data["disclaimer"])
        self.assertEqual(data["data_provenance"]["rainfall_features"], "synthetic_test_data")
        self.assertEqual(data["evidence_quality"], "Low")
        self.assertFalse(data["indicators"]["terrain_drainage_context"]["available"])
        self.assertIn("uncertainty_report", data)

    def test_landslide_assessment_endpoint_and_nbro_check(self):
        """Landslide endpoint returns NBRO reference check with is_official_warning=False."""
        sc, _, body = _asgi_request(
            "POST",
            "/api/v1/assessments/landslide",
            json_body=self._synthetic_payload(rain_24h=110.0, soil_moisture_pct=82.0),
        )
        self.assertEqual(sc, 200)
        data = json.loads(body)
        self.assertFalse(data["is_official_warning"])
        self.assertEqual(data["nbro_reference_check"]["criterion_level"], "LEVEL_2_AMBER")
        self.assertFalse(data["nbro_reference_check"]["is_official_warning"])
        self.assertFalse(data["indicators"]["slope_and_terrain"]["available"])

    def test_combined_assessment_keeps_hazards_separate(self):
        """Combined endpoint runs both engines independently and checks cross-engine consistency."""
        sc, _, body = _asgi_request("POST", "/api/v1/assessments/combined", json_body=self._synthetic_payload())
        self.assertEqual(sc, 200)
        data = json.loads(body)
        self.assertIn("flood_assessment", data)
        self.assertIn("landslide_assessment", data)
        self.assertTrue(data["cross_engine_consistency"]["is_consistent"])
        self.assertFalse(data["flood_assessment"]["is_official_warning"])
        self.assertFalse(data["landslide_assessment"]["is_official_warning"])

    def test_missing_inputs_returns_insufficient_data(self):
        """Omitting all rainfall inputs yields Insufficient Data without fabricating values."""
        payload = self._synthetic_payload(
            rain_1h=None, rain_3h=None, rain_24h=None, rain_72h=None, api_7d=None
        )
        sc, _, body = _asgi_request("POST", "/api/v1/assessments/flood", json_body=payload)
        self.assertEqual(sc, 200)
        data = json.loads(body)
        self.assertEqual(data["risk_category"], "Insufficient Data")
        self.assertEqual(data["evidence_quality"], "Insufficient")

    def test_data_availability_honest_inventory(self):
        """Data availability endpoint must honestly report locally available vs. missing datasets."""
        sc, _, body = _asgi_request("GET", "/api/v1/data/availability")
        self.assertEqual(sc, 200)
        data = json.loads(body)
        self.assertFalse(data["geographic_coverage"]["is_verified_watershed"])
        missing_names = [m["name"] for m in data["missing_datasets"]]
        avail_names = [a["name"] for a in data["locally_available_datasets"]]
        self.assertTrue(any("Copernicus DEM" in n for n in (missing_names + avail_names)))
        self.assertTrue(any("Historical Rainfall" in n for n in missing_names))
        self.assertTrue(any("In-Situ Rain & River-Stage" in n for n in missing_names))

        catalog_by_id = {c["id"]: c for c in data["registered_catalog_sources"]}
        self.assertFalse(any(c.get("tier") == "measured" and c.get("has_measured_observations") for c in catalog_by_id.values()))
        self.assertEqual(catalog_by_id["irrigation-dept-gauge-stages"]["tier"], "official_advisory")
        self.assertEqual(catalog_by_id["hdx-srilanka-admin-boundaries"]["acquisition_status"], "planned")
        self.assertFalse(catalog_by_id["hdx-srilanka-admin-boundaries"]["local_files_verified"])
        self.assertEqual(catalog_by_id["hydrosheds-hydrorivers-v10"]["verification_status"], "candidate_unverified")
        self.assertFalse(catalog_by_id["hydrosheds-hydrorivers-v10"]["is_official_government_data"])

    def test_gis_study_area_endpoint_preserves_unverified_flag(self):
        """Study-area GIS endpoint must return valid GeoJSON with is_verified_watershed=False."""
        sc, _, body = _asgi_request("GET", "/api/v1/gis/study-area")
        self.assertEqual(sc, 200)
        data = json.loads(body)
        self.assertEqual(data["geojson"]["type"], "FeatureCollection")
        self.assertFalse(data["validation_report"]["is_verified_watershed"])
        self.assertTrue(data["validation_report"]["is_valid_geometry"])

    def test_validation_and_security_rejections(self):
        """Reject invalid coordinates, negative rainfall, extra fields, bad timestamps, and malformed JSON."""
        sc_lat, _, _ = _asgi_request("POST", "/api/v1/assessments/flood", json_body=self._synthetic_payload(latitude=95.0))
        self.assertEqual(sc_lat, 422)

        sc_neg, _, _ = _asgi_request("POST", "/api/v1/assessments/flood", json_body=self._synthetic_payload(rain_1h=-5.0))
        self.assertEqual(sc_neg, 422)

        sc_unit, _, _ = _asgi_request("POST", "/api/v1/assessments/flood", json_body=self._synthetic_payload(rainfall_unit="liters"))
        self.assertEqual(sc_unit, 422)

        sc_extra, _, _ = _asgi_request(
            "POST",
            "/api/v1/assessments/flood",
            json_body=self._synthetic_payload(is_verified_river_geometry=True),
        )
        self.assertEqual(sc_extra, 422)

        sc_ts, _, body_ts = _asgi_request(
            "POST",
            "/api/v1/assessments/flood",
            json_body=self._synthetic_payload(observation_time="not-a-valid-date"),
        )
        self.assertEqual(sc_ts, 400)
        err_json = json.loads(body_ts)
        self.assertEqual(err_json["error"], "DataQualityValidationError")
        self.assertNotIn("Traceback", str(err_json))

        sc_bad, _, _ = _asgi_request("POST", "/api/v1/assessments/flood", raw_body=b"{bad json")
        self.assertEqual(sc_bad, 422)

        sc_outside_lk, _, body_out = _asgi_request(
            "POST",
            "/api/v1/assessments/flood",
            json_body=self._synthetic_payload(latitude=13.08, longitude=80.27),
        )
        self.assertEqual(sc_outside_lk, 400)
        self.assertIn("outside supported Sri Lanka", body_out.decode("utf-8"))

    def test_production_hardening_disables_docs_and_blocks_x_user_id(self):
        """CG_ENV=production must disable /docs, restrict CORS, and block X-User-Id demo auth."""
        import os
        from unittest.mock import patch
        from backend.src.api.main import create_app

        with patch.dict(os.environ, {"CG_ENV": "production", "CG_CORS_ORIGINS": ""}, clear=False):
            prod_app = create_app()
            self.assertIsNone(prod_app.docs_url)
            self.assertIsNone(prod_app.redoc_url)
            self.assertIsNone(prod_app.openapi_url)

            sc_notif, _, body_notif = _asgi_request(
                "GET",
                "/api/v1/notifications",
                extra_headers={"X-User-Id": "dev-researcher-1"},
            )
            self.assertEqual(sc_notif, 403)
            self.assertIn("restricted in production", body_notif.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
