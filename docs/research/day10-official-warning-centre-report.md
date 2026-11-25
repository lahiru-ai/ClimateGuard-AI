# ClimateGuard AI — Day 10 Official Disaster Warning Information Centre Report

**Date**: 2026-11-25  
**Base Commit**: `587e4af`  
**Status**: Complete (79/79 backend tests + `tsc` + `eslint` + `next build` passed; awaiting approval for Day 11)  

---

## 1. Official Sri Lankan Sources Investigated

| Authority | Portal & Archive URLs | Formats | Languages | Automated Access |
|---|---|---|---|---|
| **DMC** | `https://www.dmc.gov.lk/` (`com_dmcreports` `report_type_id=8` flood, `5` landslide) | PDF, HTML | `en`, `si`, `ta` | Public PDF archives + RSS hooks; no official JSON API |
| **Department of Irrigation** | `https://irrigation.gov.lk/web/index.php?lang=en` (`Itemid=206&id=35`) | PDF, HTML | `en`, `si`, `ta` | Public HTML/PDF notices; no public REST API |
| **Department of Meteorology** | `https://meteo.gov.lk/`, `https://was.meteo.gov.lk/` | CAP 1.2 XML, RSS, JSON, PDF | `en`, `si`, `ta` | CAP 1.2 RSS (`/cap/{lang}/rss.xml`) & read-only `/api/warnings?lang={lang}` |
| **NBRO** | `https://www.nbro.gov.lk/` (archived via DMC `report_type_id=5`) | PDF, HTML | `en`, `si`, `ta` | District/DSD PDF bulletins; no public JSON API |

---

## 2. Warning Data Model, Ingestion & Endpoints

- **Service ([warning_service.py](file:///d:/ClimateGuard%20AI/backend/src/services/warning_service.py))**:
  - `OfficialWarningRecord` with 18+ normalized fields, `original_language`, `original_text`, optional `translations`, `original_bulletin_url` validation, and `is_sample_fixture` guard.
  - Explicit status resolution: `withdrawn` (if withdrawal notice exists) $\rightarrow$ `unknown` (if `valid_until_timestamp` missing or `listing_title_only_unverified`) $\rightarrow$ `expired` (if past `valid_until_timestamp`) $\rightarrow$ `active` (only when verified and within validity window).
  - Deduplication by `(authority, ref_no)` or `(authority, url, issued_timestamp)` and Kalu Ganga priority sorting without inferring basin coverage from district names alone.
  - Ingestion: Reads verified bulletins from `data/warnings/verified_bulletins.json` when present; returns `[]` honestly otherwise.
- **FastAPI Endpoints ([routes.py](file:///d:/ClimateGuard%20AI/backend/src/api/v1/routes.py))**:
  - `GET /api/v1/warnings` (filters: `hazard_type`, `issuing_authority`, `district`, `river_basin`, `status`, `issue_date`)
  - `GET /api/v1/warnings/summary`
  - `GET /api/v1/warnings/sources`
  - `GET /api/v1/warnings/{warning_id}`
- **Frontend ([warning-centre/page.tsx](file:///d:/ClimateGuard%20AI/frontend/src/app/warning-centre/page.tsx))**:
  - Emergency hotline (`117`), strict official vs. prototype separation banner, status count cards, hazard/authority/district/status filters, warning cards, honest empty state, and official source directory.

---

## 3. Verification Results

- **Backend (`python -m pytest backend/tests`)**: **79 passed in 0.90s** (includes 5 new Day 10 tests in [test_warning_centre.py](file:///d:/ClimateGuard%20AI/backend/tests/test_warning_centre.py) using `is_sample_fixture=True`).
- **TypeScript (`npm --prefix frontend run typecheck`)**: `tsc --noEmit` exited `0`.
- **ESLint (`npm --prefix frontend run lint`)**: `✔ No ESLint warnings or errors`.
- **Production Build (`npm --prefix frontend run build`)**:
  ```text
  ✓ Compiled successfully in 2.5s
  ✓ Generating static pages (11/11)
  ```
  `/warning-centre` built at `5.3 kB` (`109 kB` First Load JS).

---

## 4. Limitations & Screenshots
1. No live scraping of external government portals is executed automatically; `0` verified bulletins are currently stored locally, so `/warnings` returns `[]` honestly.
2. No browser screenshots were captured in this session.
