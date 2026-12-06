# ClimateGuard AI: Journey Weather Intelligence — Phase 3 Frontend Implementation Report

**Date:** 2026-12-05  
**Route:** `/journey-weather`  

---

## 1. Components Created & Updated

| File | Role |
| :--- | :--- |
| `frontend/src/lib/types.ts` | Added `JourneyWaypointInput`, `JourneyRouteRequest`, `JourneyRouteResponse`, `JourneyCheckpointWeather`, `JourneyWeatherReportResponse`, and supporting interfaces matching `backend/src/api/schemas.py`. |
| `frontend/src/lib/api-client.ts` | Added `calculateJourneyRoute()` (`POST /api/v1/journey/route`) and `generateJourneyReport()` (`POST /api/v1/journey/report`) with `AbortSignal` and `requestJsonWithTimeout()` support. |
| `frontend/src/components/LocationSearchInput.tsx` | Reusable debounced (400 ms) Sri Lankan location search input reusing `climateGuardApi.searchLocations()`, displaying ambiguity notices and locked coordinates. |
| `frontend/src/components/JourneyWeatherMap.tsx` | Reusable Leaflet map (`isolate z-0`) rendering the backend GeoJSON `LineString` route, origin/stop/intermediate/destination markers with sequence tooltips, `Fit Route` bounds control, and bidirectional checkpoint selection. |
| `frontend/src/components/JourneyTimelineAndCards.tsx` | Chronological checkpoint timeline strip and detailed checkpoint inspector showing ETA vs. `forecast_timestamp_used` + offset, availability/stale badges, and all 13 weather variables (`"Unavailable"` for `null`). |
| `frontend/src/app/journey-weather/page.tsx` | Main `/journey-weather` page with Origin/Destination/Swap/Stops form, `Asia/Colombo` departure date/time picker, scientific caveat banner, Journey Overview, `JourneyWeatherMap`, Descriptive Summary, Separate Official Advisories card, and Timeline. |
| `frontend/src/components/AppShell.tsx` | Added `"Journey Weather"` (`/journey-weather`) to `NAV_ITEMS`, keeping `"Weather Explorer"` separate. |
| `frontend/tests/journey-weather.test.mjs` | Node built-in test suite covering `Asia/Colombo` formatting, null preservation, complete/stale/unavailable checkpoint states, and `400` out-of-Sri-Lanka error handling. |

---

## 2. Verification Results

- **Frontend Unit & Mocked API Tests (`node --test tests/weather-explorer.test.mjs tests/journey-weather.test.mjs`):** **5 passed**, 0 failed.
- **TypeScript (`npm run typecheck`):** Passed (`0` errors).
- **ESLint (`npm run lint`):** Passed (`No ESLint warnings or errors`).
- **Next.js Production Build (`npm run build`):** Passed (all **15** static pages compiled, including `/journey-weather` at `11.2 kB` / `119 kB` First Load JS, `/weather-explorer`, `/`, `/risk-map`, `/flood-assessment`, `/landslide-assessment`, and `/warning-centre`).

### Browser Verification (`http://localhost:3001/journey-weather`)
- **Desktop (`1280x800`):**
  - `GET /journey-weather` returned `HTTP 200 OK` with `0` console errors.
  - Verified Origin/Destination inputs, Swap button, Add/Remove Stop (`0/5` ↔ `1/5`), Departure Date/Time (`Asia/Colombo`), Travel Mode (`Driving`), and scientific caveat banner.
  - Submitting **Generate Journey Weather** sent `POST http://127.0.0.1:8000/api/v1/journey/report`, which returned `HTTP 503 Service Unavailable` (`"OPENROUTESERVICE_API_KEY is not configured on the backend."`); the UI displayed the error banner cleanly without crashing.
- **Mobile (`375x812`):**
  - `0` horizontal overflow (`360px` content width within `375px` viewport).

---

## 3. Known Limitations

1. **Live Route & Map Render in Browser Unverified Without ORS Key:** Because `OPENROUTESERVICE_API_KEY` was not configured in the local backend during browser testing and the `webview_browser` sandbox does not support `page.route()` request interception, the post-submit rendered `JourneyWeatherMap` and Checkpoint Timeline states were verified via TypeScript, ESLint, `next build`, and `node:test` mocked-API tests rather than live browser DOM rendering.
2. **Static Driving Estimates:** Route durations and ETAs do not model live Sri Lankan traffic or road closures, and forecasts remain Open-Meteo NWP model estimates.
