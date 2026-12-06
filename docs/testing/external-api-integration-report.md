# ClimateGuard AI — External API Integration Report

**Audit Date:** 2026-12-06 (`+05:30`)  
**Strict Rule:** Live-verified services are separated cleanly from unconfigured/unavailable or mocked integrations. Zero secrets or API keys are disclosed.

---

## 1. External Integrations Audit Matrix

| Service | Provider / Endpoint | Key / Auth Status | Live Test Outcome | Mocked / Fallback Behaviour | Final Status |
|---|---|---|---|---|---|
| **Open-Meteo Forecast API** | `https://api.open-meteo.com/v1/forecast` | Public (no key required) | `OpenMeteoExplorerClient.fetch_point_forecast(6.6828, 80.3992, 24)` returned `24` hourly points (`3.77s`, `elevation=40.0m`, `Asia/Colombo`), plus `/api/v1/weather/explore` & `/risk-map/point` HTTP `200` | Tested with `httpx.MockTransport` & TTL stale-cache recovery in `pytest` | **PASS** *(Live verified)* |
| **Open-Meteo Geocoding API** | `https://geocoding-api.open-meteo.com/v1/search` | Public (`countryCode=LK`) | `search_locations("Ratnapura")` returned `2` LK results (`1.31s`–`9.29s`); `/api/v1/locations/search` HTTP `200` | Tested with mocked transport in `test_weather_explorer.py` | **PASS** *(Live verified)* |
| **OpenRouteService Directions V2** | `https://api.heigit.org/openrouteservice/v2/directions/driving-car/geojson` | `OPENROUTESERVICE_API_KEY` configured in `.env` (secret hidden) | Live Colombo → Kandy route (`121.31 km`, `127.2 min`) + `/api/v1/journey/route` & `/report` HTTP `200` | Tested with `httpx.MockTransport` in `test_journey_routing.py` & `test_journey_weather.py` | **PASS** *(Live verified)* |
| **UCSB CHIRPS v3.0 COGs** | `https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/` | Public (no key required) | National RNL (`1981–2026`) & SAT (`1998–2026`) archives pre-acquired and bit-verified offline (`2020-01-01` previously compared vs live COG) | Used strictly offline for research analysis (not probed during runtime API audit) | **PASS** *(Offline processed archive)* |
| **Ollama Local LLM** | `http://127.0.0.1:11434` (`qwen3.5:9b`) | Local service (no key) | Connection refused (`Local Ollama service is not reachable`); `/api/v1/assistant/health` reports `llm_available=false`, `fallback_mode_ready=true`; `/chat` returns `[Notice (fallback_no_llm)]` | Unit-tested in `test_assistant.py` (`Mocked` provider) | **BLOCKED** *(Service offline; FAQ fallback PASS)* |
| **Dept. of Meteorology WAS API** | `https://was.meteo.gov.lk/api` | `METEO_WAS_API_KEY` not configured | Fails safely with `MeteoAPIError` without fabricating empty warnings | Unit-tested in `test_warning_centre.py` / `test_notifications.py` (`MOCKED`) | **BLOCKED** *(Credentials unavailable)* |
| **Email SMTP Adapter** | Configured `SMTP_HOST/USER/PASS` | Not configured | `EmailDeliveryAdapter.is_configured() == False` -> `SKIPPED_UNCONFIGURED`; transport is prototype placeholder | Unit-tested in `test_notifications.py` (`MOCKED`) | **MOCKED** *(Credentials missing & transport placeholder)* |
| **Web Push (VAPID)** | Configured `VAPID_PUBLIC/PRIVATE_KEY` | Not configured | `WebPushDeliveryAdapter.is_configured() == False` -> `SKIPPED_UNCONFIGURED`; transport is prototype placeholder | Unit-tested in `test_notifications.py` (`MOCKED`) | **MOCKED** *(Credentials missing & transport placeholder)* |
| **WhatsApp Business Adapter** | `WHATSAPP_API_TOKEN` | Not configured | Safety precheck + unconfigured skip verified | Future adapter placeholder | **MOCKED** *(Not implemented / credentials missing)* |
| **Supabase / PostgreSQL** | `SUPABASE_URL`, `SUPABASE_KEY`, `DATABASE_URL` | None configured in `.env` | Application uses local `data/weather.db` SQLite for weather & in-memory dicts for notifications | N/A | **NOT_TESTED** *(Not configured/wired)* |
