# ClimateGuard AI: Journey Weather End-to-End Verification Report

**Date:** 2026-12-05  
**Test Journey:** Kuliyapitiya, Sri Lanka (`7.4688, 80.0401`) → Kurunegala, Sri Lanka (`7.4839, 80.3683`)  
**Scope:** Live Open-Meteo Geocoding, Live OpenRouteService Directions V2, Live Open-Meteo Multi-Point Forecasts, Error/Edge Cases, and Desktop & Mobile Browser E2E Verification  

---

## 1. Configuration & Critical Live Finding

- **API Key Configuration:** Confirmed `OPENROUTESERVICE_API_KEY` was loaded from `.env` (`len = 120`, never logged or exposed). Missing-key behavior was verified on an unconfigured instance (`HTTP 503`).
- **ORS Endpoint Migration Discovered & Resolved:**
  - Live testing revealed `https://api.openrouteservice.org/v2/directions/driving-car/geojson` was shut down on `2026-11-24` (`HTTP 410 Gone`).
  - Updated `backend/src/data/openrouteservice_client.py` (`ORS_DIRECTIONS_GEOJSON_URL`) to HeiGIT's unified endpoint:
    `https://api.heigit.org/openrouteservice/v2/directions/driving-car/geojson`
  - Also hardened `_post_directions()` so any unexpected non-2xx status raises `RoutingUpstreamError` (`HTTP 502`) rather than an unhandled `HTTPStatusError` (`HTTP 500`).

---

## 2. Live Backend Journey Test (`Kuliyapitiya → Kurunegala`)

### Geocoding (`GET /api/v1/locations/search`)
- **Kuliyapitiya:** `HTTP 200` (`7.4688, 80.0401`, North Western Province, `is_ambiguous: false`).
- **Kurunegala:** `HTTP 200` (`7.4839, 80.3683`, North Western Province, `is_ambiguous: true`, `count: 2`).

### Routing & Checkpoints (`POST /api/v1/journey/route`)
- **Status:** `HTTP 200` (`1,982.6 ms` uncached)
- **Distance & Duration:** `40.28 km`, `45.8 min` (static OSM estimate)
- **Geometry:** `491` road vertices (`GeoJSON LineString`)
- **Checkpoints Generated:** `3` (`Kuliyapitiya` at `0.0 km`, `Checkpoint 1` at `20.0 km`, `Kurunegala` at `40.28 km`)

### Live Weather Report & Forecast Matching (`POST /api/v1/journey/report`)
- **Departure Time Tested (Backend Script):** `2026-12-05T13:00:00+05:30` (`Asia/Colombo`)
- **1st Report Call (route cached, live Open-Meteo fetch):** `HTTP 200` in `2,692.2 ms` (`route_cache.is_cached: true`, `checkpoints_with_forecast: 3/3`)
- **2nd Report Call (both route & weather cached):** `HTTP 200` in **`59.0 ms`** (`route_cached: true`, `all_checkpoints_cached: true`)

| # | Checkpoint | Coordinates (`lat, lon`) | Distance | ETA (`Asia/Colombo`) | Forecast Hour Used | Offset | Temp | Rain | Precip Prob | Wind |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | Kuliyapitiya (Origin) | `7.46879, 80.04002` | `0.0 km` | `13:00:00+05:30` | `13:00:00+05:30` | `0.0 min` | `28.0 °C` | `0.0 mm` | `93%` | `18.4 km/h` |
| 2 | Checkpoint 1 (Intermediate) | `7.43586, 80.21003` | `20.0 km` | `13:22:18+05:30` | `13:00:00+05:30` | `-22.3 min` | `27.3 °C` | `0.0 mm` | `93%` | `19.3 km/h` |
| 3 | Kurunegala (Destination) | `7.48418, 80.36824` | `40.28 km` | `13:45:49+05:30` | `14:00:00+05:30` | `+14.2 min` | `27.4 °C` | `0.4 mm` | `100%` | `15.9 km/h` |

*All 3 checkpoints used `Asia/Colombo (+05:30)`, respected the `<= 30 min` matching tolerance, and accurately shifted Checkpoint #3 to the `14:00` forecast hour.*

---

## 3. Error & Edge-Case Results

| Test Case | Observed Result |
| :--- | :--- |
| Missing `OPENROUTESERVICE_API_KEY` | `HTTP 503` (`"OPENROUTESERVICE_API_KEY is not configured on the backend."`) |
| Invalid WGS84 origin (`lat: 120.0`) | `HTTP 422` (Pydantic validation) |
| Ocean origin (`6.0, 79.0`) | `HTTP 400` (Sri Lanka boundary rejection) |
| Ocean destination (`7.0, 82.5`) | `HTTP 400` (Sri Lanka boundary rejection) |
| Ambiguous location (`Kurunegala`) | `HTTP 200` (`is_ambiguous: true`, `count: 2`, ambiguity banner displayed in UI) |
| Past departure (`2020-01-01T10:00:00+05:30`) | `HTTP 400` |
| Departure outside 7-day horizon (`+10 days`) | `HTTP 200` (Route returned; `3/3` checkpoints marked `unavailable`, zero fabricated weather) |
| ORS rate limit (`429`) & Open-Meteo timeout | Verified in `test_journey_routing.py` & `test_journey_weather.py` (`11/11` passed) |

---

## 4. Live Frontend Browser Verification (`/journey-weather`)

### Desktop (`1280x800`)
- **Search & Selection:** Searched `"Kuliyapitiya"` (`HTTP 200`, 1 match) and `"Kurunegala"` (`HTTP 200`, 2 matches with ambiguity notice).
- **Report Generation (`14:00 IST` departure):** `POST /api/v1/journey/report` returned `HTTP 200` (`40.3 km`, `46 min (static est.)`, `14:00 → 14:45 IST`).
- **Map & Timeline Synchronization:**
  - Road polyline (`#38bdf8`) and all 3 checkpoint markers rendered on Leaflet.
  - Clicking **Map Marker #2** highlighted Marker #2 (yellow), highlighted Timeline Card #2, and updated the Detail Inspector (`14:22 IST`, `Forecast Hour Used: 14:00 IST`, offset `-22.3m`, `27.2 °C`, `Thunderstorm`).
  - Clicking **Timeline Card #3** highlighted Marker #3 (yellow) on the map, reverted Marker #2, and updated the Detail Inspector (`14:45 IST`, `Forecast Hour Used: 15:00 IST`, offset `+14.2m`, `26.1 °C`, `0.1 mm`, `Slight rain showers`).
- **Summary & Advisories:** Journey Summary (`26.1 – 27.2 °C`, `Max Forecast Rain: 0.7 mm/h`, `Max Wind Gusts: 40.3 km/h`, `Min Visibility: 2420 m`) and separate Official Advisories card rendered cleanly with `0` browser console errors.

### Mobile (`375x812`)
- `0` horizontal overflow (`360px` content width within `375px` viewport).
- Scrolled map panes, popup, zoom controls, and `Fit Route` button stayed cleanly **behind** the `64px` sticky top header (`isolate z-0` verified).

---

## 5. Known Limitations
1. **Static Driving Estimates:** Route durations (`45.8 min`) do not model live traffic or temporary road closures.
2. **Leaflet Popup Behavior:** When selecting a different checkpoint card from the Timeline while a map marker's popup is open, the previous marker's popup remains open until dismissed (minor UX polish item).
3. **Local Zombie Socket on Port 8000:** During local testing, an orphaned Windows socket held port `8000`, so live browser verification ran against a clean backend on port `8002` and frontend on port `3002` (with `frontend/.env.local` restored to `8000` afterward).
