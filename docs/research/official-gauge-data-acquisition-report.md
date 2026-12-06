# Official Meteorological & Hydrological Gauge Acquisition Report (Dataset I)

## 1. Summary Status: `SOURCE_IDENTIFIED` (Institutional Request Required)
No open machine-readable bulk historical station archive (CSV/Excel/API/NetCDF) was found on any verified public Sri Lankan meteorological or irrigation portal. Accordingly, **zero fabricated or scraped unofficial substitute numbers** are treated as official gauge measurements.

## 2. Live Endpoint Verification Summary
| Agency & Portal | Verified URL | HTTP Status | Findings |
|---|---|---:|---|
| Department of Meteorology Sri Lanka | `https://www.meteo.gov.lk/` | `200` | Exposes public advisory PDFs (`el_nino_updates.pdf`, daily/seasonal summaries) & navigation (`Observation Data`, `PRISM`, `City Forecast`) without bulk historical CSV download. |
| Department of Irrigation Sri Lanka | `https://www.irrigation.gov.lk/web/index.php?lang=en` | `200` | Institutional portal & RTI information officers directory (`20261001_infromation_officers.pdf`, HTTP `200`); no open public historical stage/discharge CSV bulk repository. |
| Irrigation Dept HMIS Portal | `https://hmis.gov.lk/` | `200` | Client-side React SPA (`Hydro-Meteorological Information System`, `/assets/index-SH-SkocQ.js` referencing internal `/api/v1/` & reservoir image endpoints); no public documented open-data bulk time-series download API. |

## 3. Formal Data Request Checklist for Research Completion
To upgrade ClimateGuard AI from satellite/reanalysis screening to calibrated flood-stage & threshold validation over Kalu Ganga:

1. **Department of Meteorology Sri Lanka (Data Request / Research Division):**
   - **Target Variables:** Daily 08:30 SLST rainfall (mm/day), missing/trace flags, station metadata (lat, lon, elevation), instrument changes.
   - **Priority Stations:** Ratnapura (main synoptic station), Kalutara, Palindanuwara / Agalawatta, Pelmadulla / Balangoda / Eheliyagoda estate gauges where available (`1981–present`).
2. **Department of Irrigation — Hydrology & Disaster Management Division:**
   - **Target Variables:** Daily/sub-daily river stage height (m), rating curves / quality-controlled discharge ($\text{m}^3/\text{s}$), and verified alert / minor flood / major flood zero-gauge datum elevations.
   - **Priority Gauging Stations (Kalu Ganga):** **Ratnapura**, **Ellagawa**, **Millakanda** (Kuda Ganga / Kukule Ganga tributary corridor), and **Putupaula** (lower Kalu Ganga / Kalutara), ideally spanning at least 2003–present (capturing May 2003, May 2016, May 2017, 2018, 2021, 2024 flood events).
