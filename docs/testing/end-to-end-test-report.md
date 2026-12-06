# ClimateGuard AI — End-to-End Test Report

**Audit Date:** 2026-12-06 (`+05:30`)  
**Servers Started for E2E:** FastAPI `uvicorn backend.src.api.main:app --host 127.0.0.1 --port 8000` + Next.js production `npm run start` (`http://localhost:3000`). Both were stopped cleanly after testing.  
**Browser Evidence Origin:** `http://localhost:3000` (host-verified via `BROWSER_HOST_FACTS`, latest screenshot `final_step_105.png`).

---

## 1. End-to-End User Journeys Executed

| Journey | Scenario Executed | Observed Outcome | Status |
|---|---|---|---|
| **1. Open Application (`/`)** | Loaded Overview at `1280×800` & `375×812` | `API Connected` (`v0.7.0-prototype`), disclaimer banner, station monitoring (`9/9`, stale `239.6h+`), 0 console/network errors | **PASS** |
| **2. National Risk Map & District Navigation (`/risk-map`)** | Loaded 25 districts + `All Sri Lanka` + Kalu Ganga layers; selected `Ratnapura`; verified header/drawer stacking after fix | Coordinates updated `(6.5799, 80.5900)`, live NWP assessment (`Flood 0.112 Low`, `Landslide 0.181 Low`), zero Leaflet overlap over `<header>` or mobile drawer | **PASS** |
| **3. Point Assessment Modes (`/risk-map`)** | Switched to `Next 24h Forecast` tab and `Synthetic Test Mode` (`rain_1h=25, rain_24h=120, rain_72h=200, soil=85`) | Forecast (`Flood 0.124`, `Landslide 0.333`) & Synthetic (`Flood 0.609 Elevated`, `Landslide 0.554 Elevated`, `NOT_APPLICABLE_SYNTHETIC` NBRO check) rendered cleanly | **PASS** |
| **4. Weather Explorer (`/weather-explorer`)** | Searched `"Ratnapura"` -> selected `Ratnapura (6.6858°N, 80.4036°E)` | Live Open-Meteo geocoding + 24h forecast (`24.3 °C`, Open-Meteo provenance) loaded with 0 console errors | **PASS** |
| **5. Journey Weather (`/journey-weather`)** | Submitted Colombo → Kandy `Generate Journey Weather` | Live OpenRouteService + Open-Meteo route (`121.5 km`, `130 min`, `7` checkpoints) with official advisory separation | **PASS** |
| **6. Manual Flood & Landslide Forms (`/flood-assessment`, `/landslide-assessment`)** | Loaded Synthetic Test Fixtures and ran assessments | Returned `0.619 Elevated` Flood, `0.605 Elevated` Landslide + `LEVEL_2_AMBER` informational NBRO ref, `Official Warning: No` | **PASS** |
| **7. Historical / Extreme Rainfall Analytics (`/rainfall-analytics`)** | Navigated to `/rainfall-analytics` | Displays honest empty-state card (`Historical dataset not yet connected`); offline national CHIRPS CSVs/GeoTIFFs remain verified separately | **PASS** *(honest empty UI)* |
| **8. Warning Centre (`/warning-centre`)** | Viewed bulletins & official sources | Honest `0/0/0/0` bulletin state + `4` verified Sri Lankan portal cards (`DMC`, `Irrigation`, `Meteo`, `NBRO`) | **PASS** |
| **9. Notifications & Dev User Auth (`/notifications`)** | Accessed with dev header (`dev-researcher-1`); audited production block (`403`) & wrong admin key (`403`) | Dev inbox/preferences UI rendered (`0` unread); prod `403` and admin `403` verified via API checks (`NO` prod login/admin UI implemented) | **PASS** *(dev guard)* / **NOT_TESTED** *(prod login UI absent)* |
| **10. External Unavailability / Offline Graceful Degradation (`/assistant`)** | Tested `/assistant` while local Ollama service was offline | `Local LLM Offline (Verified FAQ Fallback Ready)` badge; prompt returned `[Notice (fallback_no_llm)]` with grounded sources | **PASS** |

---

## 2. Scientific Integrity Checks Across Live Outputs

- **Uncalibrated Indices != Probabilities:** Labels explicitly read `Provisional Index (0–1, Not a Probability)` (`is_official_warning: false`).
- **CHIRPS & Open-Meteo Identified as Gridded Estimates:** `is_physical_observation: false`, explicit NWP/pentadal disaggregation caveats shown.
- **Copernicus GLO-30 Identified as DSM:** Terrain context explicitly states DSM (`~30.8 m`), `elevation_m: None` outside Kalu Ganga AOI (`Reduced-Capability Mode`), `hydrology_validated: false`.
- **Missing Values Never Zero-Filled:** Null precipitation/terrain/missing station histories preserved as `None` / `"Unavailable"` / `"Insufficient Data"`.
- **Unvalidated Terrain Indicators Gated:** `flow_accumulation_cells` and `twi` listed in `excluded_unvalidated_indicators` unless validated.
