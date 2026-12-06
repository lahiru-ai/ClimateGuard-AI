# ClimateGuard AI — Frontend Functional Test Report

**Audit Date:** 2026-12-06 (`+05:30`)  
**Stack:** Next.js `15.5.29` (React `19.0.0`, TypeScript `5.7.2`, TailwindCSS, Leaflet `1.9.4`)

---

## 1. Build, Typecheck & Lint Verification (Post-Fix Final Run)

| Command (`frontend/`) | Outcome | Status |
|---|---|---|
| `npm run typecheck` (`tsc --noEmit`) | Zero TypeScript errors | **PASS** |
| `npm run lint` (`next lint`) | Zero ESLint warnings or errors | **PASS** |
| `npm run build` (`next build`) | `15/15` static routes compiled cleanly | **PASS** |

---

## 2. Route-by-Route Live Browser Verification (`http://localhost:3000`)

| Route | Desktop (`1280×800`) | Console / API Errors | Interactive / State Checks | Final Status |
|---|---|---|---|---|
| `/` (Overview) | HTTP `200`, no overflow (`1264.8px <= 1280px`) | `0` console, `0` failed | `API Connected`, Risk Overview (`Insufficient Data`), Weather (`9/9` stations, `stale 239.6h+`), Availability summary | **PASS** |
| `/risk-map` | HTTP `200`, no overflow | `0` console, `0` API errors *(1 cancelled OSM tile on pan)* | `25` districts loaded, `Ratnapura` selection + Live assessment, `Next 24h Forecast` tab (`0.124`/`0.333`), `Synthetic Test Mode` submit (`0.609` Elevated / `0.554` Elevated), Temporal Assessment Log updated, disclaimer & NBRO separation preserved | **PASS** *(after UI fixes)* |
| `/weather-explorer` | HTTP `200`, no overflow | `0` console, `0` API errors | Initial Colombo 24h forecast + live search `"Ratnapura"` -> `24.3 °C`, 24 hourly rows, Open-Meteo provenance | **PASS** |
| `/journey-weather` | HTTP `200`, no overflow | `0` console, `0` failed | Colombo → Kandy (`121.5 km`, `130 min`, `7` checkpoints), OpenRouteService + Open-Meteo provenance | **PASS** |
| `/flood-assessment` | HTTP `200`, no overflow | `0` console, `0` failed | `Load Synthetic Test Fixture` + submit -> `0.619` (`Elevated`), `HIGH_UNCERTAINTY`, `Official Warning: No` | **PASS** |
| `/landslide-assessment` | HTTP `200`, no overflow | `0` console, `0` failed | `Load Synthetic Test Fixture` + submit -> `0.605` (`Elevated`), `LEVEL_2_AMBER` informational NBRO ref | **PASS** |
| `/rainfall-analytics` | HTTP `200`, no overflow | `0` console, `0` failed | Honest empty state (`"Historical dataset not yet connected"` — offline national CHIRPS research CSVs not yet wired to API) | **PASS** *(honest stub)* |
| `/warning-centre` | HTTP `200`, no overflow | `0` console, `0` failed | Honest `0` active bulletins + `4` official Sri Lankan portals (DMC, Irrigation, Meteo, NBRO) | **PASS** |
| `/notifications` | HTTP `200`, no overflow | `0` console, `0` failed | `User: dev-researcher-1`, `0` unread, preferences form | **PASS** *(sticky sidebar fixed)* |
| `/data-sources` | HTTP `200`, no overflow | `0` console, `0` failed | DEM terrain table (`9` stations), river status, `5` missing datasets, `8` catalog sources | **PASS** |
| `/assistant` | HTTP `200`, no overflow | `0` console, `0` failed | `Local LLM Offline (Verified FAQ Fallback Ready)`; sample query returned `[Notice (fallback_no_llm)]` | **PASS** |
| `/about` | HTTP `200`, no overflow | `0` console, `0` failed | `research_and_demonstration_prototype_unvalidated` governance disclosures | **PASS** |

**Mobile (`375×812`) Audit (`/`, `/risk-map`):** `html`/`body`/`main`/`header` all `360px` (`<= 375px`, zero page horizontal overflow); navigation drawer open/close verified; Leaflet zoom controls cleanly occluded behind drawer after fix.

---

## 3. Frontend Defects Found & Fixed

1. **`BUG-03` (`HIGH`/`MEDIUM`) — Leaflet Z-Index Overlap on `/risk-map`:** `LeafletRiskMap.tsx` lacked `isolate z-0`, allowing Leaflet panes (`z-index: 400+`) to render over the sticky `<header>` (`z-20`), open mobile navigation drawer (`z-40`), and intercept scroll-adjacent clicks. Fixed by adding `isolate z-0` (`SriLankaWeatherMap.tsx` and `JourneyWeatherMap.tsx` already had it) and re-verified on live desktop & mobile screenshots.
2. **`BUG-04` (`LOW`) — Desktop Sidebar Scrolling Out of View (`AppShell.tsx`):** `<aside>` used `lg:static`, leaving a blank `256px` left column when scrolling long pages. Fixed with `lg:sticky lg:top-0 lg:h-screen lg:shrink-0` and re-verified on `/notifications`, `/about`, and `/risk-map`.

## 4. Remaining Missing / Unbuilt UI Features (Honest Inventory)
- **No Production Authentication / Admin Dashboard UI:** Notifications uses a hardcoded `DEV_USER_ID = "dev-researcher-1"` in `/notifications`; there is no login screen or admin collection dashboard UI (`NOT_IMPLEMENTED` / `NOT_TESTED` in UI).
- **National Rainfall & Extreme Research Charts (`/rainfall-analytics`):** Currently an honest placeholder card (`Historical dataset not yet connected`); offline research CSVs/GeoTIFFs in `data/processed/national/rainfall/` are not exposed via UI endpoints yet.
