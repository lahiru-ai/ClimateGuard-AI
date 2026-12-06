# ClimateGuard AI — Official Reference Data Acquisition & Institutional Coordination Report (Kalu Ganga Basin)

> **Scope & Scientific Integrity Disclaimer:** ClimateGuard AI is an academic flood and landslide risk intelligence research prototype for the **Kalu Ganga Basin** (Ratnapura and Kalutara districts, Sri Lanka) — **not** an operational public early-warning system. Existing application code, risk weights, thresholds, API endpoints, frontend UI, `data/weather.db`, UNDRR DesInventar (`1974–2019`), CHIRPS v3.0, ISRIC SoilGrids, Copernicus DEM, and candidate HydroSHEDS layers were left **100% unmodified** during this milestone. All institutional request drafts remain `NOT_SUBMITTED`, and no authentication gates were bypassed.

---

## 1. Executive Summary

This report documents the deep portal audit, evidence-category classification, international authenticated dataset verification, and institutional coordination package prepared for ClimateGuard AI's transition toward authoritative ground-truth calibration and validation:

1. **Five Sri Lankan Institutional Portals Deep-Probed:**
   - **Department of Irrigation (`irrigation.gov.lk` / `hmis.gov.lk`):** `HTTP 200`, Hydrology & Disaster Management Division (`id=27`) manages 42 permanent, 66 peripheral, 106 automated, and 56 external stations; `hmis.gov.lk` is a React SPA (`/api/v1/maps/`, `/api/v1/reservoir/images/`). **No open bulk historical stage/discharge CSV/API exists** (`INSTITUTIONAL_REQUEST_REQUIRED`).
   - **Department of Meteorology (`meteo.gov.lk`):** `HTTP 200`, `content.json` (`22,705` bytes) exposes PDF advisories and WFP PRISM link (`https://prism.lka.wfp.org/`), while `weather.meteo.gov.lk` timed out (`ConnectTimeoutError`). Confirms **08:30 SLST (03:00 UTC)** 24-hour rainfall convention, with **no open bulk historical station CSV/API** (`INSTITUTIONAL_REQUEST_REQUIRED`).
   - **National Building Research Organisation (`nbro.gov.lk` / `realtimerainfallmap.nbri.lk`):** `HTTP 200`, LRRMD (`id=21`) and `Landslide Maps` (`id=25`) publish `1:50,000` and `1:10,000` web preview tiles only; `realtimerainfallmap.nbri.lk` embeds live `server.nbri.lk` telemetry thresholds. **No open GIS landslide inventory or zonation shapefile download exists** (`INSTITUTIONAL_REQUEST_REQUIRED`).
   - **Geological Survey and Mines Bureau (`gsmb.gov.lk`):** `HTTP 200`, confirms `21` `1:100,000` provisional geology sheets (`22` in library index), `1:50,000` Quaternary Kalutara (Sheet 73, 2012), and `1:250,000` South-West Quadrant (2016) are physical/purchased sheets via Map Sales (`id=150`), with **no open GIS download** (`INSTITUTIONAL_REQUEST_REQUIRED`).
   - **Disaster Management Centre (`dmc.gov.lk` / `desinventar.lk:8081`):** `com_dmcreports` (`HTTP 200`) hosts **2,266+ pages** (`limitstart=22650`) of public daily PDF bulletins spanning at least `2018–2026`. Meanwhile, `desinventar.lk:8081/DesInventar/results.jsp?countrycode=sl` returned `HTTP 200` (`144,175 hits`) during this check, **ignoring** GET date-filter parameters (`fechai`/`fechaf` still returned `144,175 hits`), confirming structured post-2019 CSV/Excel extraction still requires formal DMC coordination (`INSTITUTIONAL_REQUEST_REQUIRED`).

2. **Two International Datasets Verified (`ACCESS_REQUIRES_AUTHENTICATION`):**
   - **NASA GPM IMERG V07 Daily Final (`GPM_3IMERGDF.07`):** OPeNDAP `.dds` metadata (`HTTP 200`) verified (`Float32 precipitation[time=1][lon=3600][lat=1800]`, `0.10°` global grid); data download redirects to NASA Earthdata Login (`urs.earthdata.nasa.gov`, `HTTP 302`). Local `_netrc` and `EARTHDATA_TOKEN` are absent.
   - **Copernicus CEMS GloFAS Historical (`cems-glofas-historical`):** EWDS STAC metadata (`HTTP 200`, `1979-01-01` to `2026-11-25`, `v4.0`/`v5.0`) verified; execution returns `HTTP 401` without `.cdsapirc`/`CDSAPI_KEY` and `CEMS-FLOODS` licence acceptance.

3. **Three Public Official Reference Samples Acquired & Hashed:**
   - Saved `meteo_content.json`, `dmc_water_level_2026_sample.pdf`, and `dmc_situation_report_2026_sample.pdf` under [`data/raw/official_reference/`](file:///d:/ClimateGuard%20AI/data/raw/official_reference/) with SHA-256 checksums in [`official-reference-portal-samples-manifest.json`](file:///d:/ClimateGuard%20AI/data/manifests/official_reference/official-reference-portal-samples-manifest.json) strictly for schema verification and reconciliation design.

---

## 2. Environment & Local Credential State

- **Active Python Environment:** `C:\Python314\python.exe` (Python `3.14.7`) verified operational for standard HTTP/JSON/GIS-pure checks (note: `.venv-gis` compiled C-extensions remain blocked under Windows Smart App Control policy, as documented in Phase 2).
- **Local Authentication State (Verified `False` across all credential stores):**
  - `~/_netrc`: `False` | `~/.netrc`: `False` | `EARTHDATA_TOKEN`: `False`
  - `~/.cdsapirc`: `False` | `CDSAPI_KEY`: `False`

---

## 3. Evidence Category Taxonomy & Master Dataset Classification

To prevent category confusion between ground measurements, satellite/model estimates, and candidate boundaries, every dataset in ClimateGuard AI is tagged with one explicit evidence category:

| Evidence Category | Definition | Datasets in ClimateGuard AI |
|---|---|---|
| `OBSERVED_GROUND_DATA` | Direct in-situ rain-gauge or river-stage/discharge measurements | **Target:** Dept of Meteorology daily 08:30 SLST gauges; Dept of Irrigation Ratnapura/Ellagawa/Millakanda/Putupaula gauges *(both `INSTITUTIONAL_REQUEST_REQUIRED`)* |
| `OFFICIAL_HISTORICAL_EVENT_RECORD` | Authoritative national/UNDRR disaster loss or landslide inventories | **Acquired:** UNDRR DesInventar `lka` (`1974–2019`, `2,300` rows); **Sample:** DMC 2026 Water-Level & Situation PDFs; **Target:** NBRO landslide inventory, DMC `2020–2026` table |
| `SATELLITE_DERIVED_DATA` | Satellite/gauge-blended gridded precipitation or Earth-observation products | **Acquired:** CHIRPS v3.0 (`rnl` & `sat`, `1981–2026`), ESA WorldCover 2021 (`10 m`); **Target:** NASA GPM IMERG V07 (`ACCESS_REQUIRES_AUTHENTICATION`) |
| `MODEL_REANALYSIS_DATA` | Hydrological/atmospheric numerical reanalysis driven by forcing models | **Target:** Copernicus CEMS GloFAS Historical `v4.0`/`v5.0` LISFLOOD `dis24` (`ACCESS_REQUIRES_AUTHENTICATION`) |
| `MODEL_PREDICTED_ENVIRONMENTAL_DATA` | Machine-learning or coarse global spatial predictions | **Acquired:** ISRIC SoilGrids 250m v2.0 (`mean`/`Q0.05`/`Q0.5`/`Q0.95`/uncertainty); GLiM `0.5°` (`NOT_SCIENTIFICALLY_SUITABLE`) |
| `OFFICIAL_MAP_REFERENCE` | Official national agency boundaries, map catalogs, or geological sheets | **Acquired:** Survey Dept HDX `cod-ab-lka` (`ADM0–ADM4`), `meteo_content.json`; **Target:** GSMB `1:100k`/`1:50k` sheets, NBRO `1:10k`/`1:50k` zonation GIS |
| `CANDIDATE_GEOGRAPHIC_REFERENCE` | Global hydrographic candidates pending official national verification | **Acquired (Pre-existing):** HydroBASINS L08 (`MAIN_BAS=4080049010`), HydroRIVERS v1.0 (`MAIN_RIV=41407423`), Copernicus DEM GLO-30 |
| `UNVERIFIED_REFERENCE` | Unverified news, social media, or uncalibrated telemetry | **Excluded** from calibration/ground-truth (e.g., `realtimerainfallmap.nbri.lk` live thresholds are NOT treated as historical landslide occurrences) |

*(Full tabular tracking: [`official-reference-data-matrix.csv`](file:///d:/ClimateGuard%20AI/docs/research/official-reference-data/official-reference-data-matrix.csv).)*

---

## 4. Institution-by-Institution Investigation Findings

### 4.1 Department of Irrigation & HMIS (`irrigation.gov.lk`, `hmis.gov.lk`)
- **Verified Status:** `irrigation.gov.lk` (`HTTP 200`) and `hmis.gov.lk` (`HTTP 200`).
- **Divisions & Contacts:**
  - **Director General:** `Eng. (Mrs.) P.M. Jayadeera` (`+94 112 584 984`, Fax `+94 112 505 890`, `info@irrigation.gov.lk`).
  - **Addl. DG (Investigation, Planning & Designs):** `Eng. (Mrs.) D.N.H.L. Madawalagama` (`+94 112 588 127`).
  - **Hydrology & Disaster Management Division (`article&id=27&Itemid=128`):** Established 1935; operates **42 permanent gauging stations**, **66 peripheral stations**, **106 automated stations**, plus **56 external rainfall/weather stations** collected semi-annually.
  - **Geo-informatics Branch (`article&id=75&Itemid=186`):** Maintains national-level irrigation spatial data layers.
  - **RTI Pathway:** Official English RTI forms (`RTI_01_english.pdf`, `RTI_10_English.pdf`) and RTI Officers directory (`20261001_infromation_officers.pdf`) are hosted on `irrigation.gov.lk`.
- **HMIS Finding:** `hmis.gov.lk` loads `/assets/index-SH-SkocQ.js`, referencing `/api/v1/maps/` and `/api/v1/reservoir/images/` for operational visualization only; no open bulk historical CSV/NetCDF download API is exposed.
- **Target Kalu Ganga Stations:** **Ratnapura**, **Ellagawa**, **Millakanda**, **Putupaula** (`2003–present` stage, rating curves, discharge, zero-gauge datums).
- **Draft Request:** [`irrigation-department-data-request.md`](file:///d:/ClimateGuard%20AI/docs/research/official-reference-data/irrigation-department-data-request.md) (`NOT_SUBMITTED`).

### 4.2 Department of Meteorology (`meteo.gov.lk`)
- **Verified Status:** `https://www.meteo.gov.lk/` (`HTTP 200`); `https://www.meteo.gov.lk/content.json` (`HTTP 200`, `22,705` bytes); `https://weather.meteo.gov.lk/` (`ConnectTimeoutError`).
- **Contacts & Leadership:**
  - **Director General:** `Mr. A.L.K. Wijemannage` (effective `03 July 2026` per homepage announcement).
  - **Address:** 383, Bauddhaloka Mawatha, Colombo 7 | **Email:** `info@meteo.gov.lk` | **Online Weather Data Email:** `computermeteo@gmail.com` | **Tel:** `+94 11 2694846/47`, `+94 11 2682669`, `+94 11 2681647` | **Weather Inquiries:** `+94 11 2 686 686`.
- **Observation Convention:** Homepage explicitly states: *"24 hour Rainfall measured during 24 hour period 8.30am of the following day"* (**08:30 SLST / 03:00 UTC**).
- **Open Data Gap:** `content.json` `weather_data` links solely to PDF bulletins (`newsLetter_pdf.pdf`, `weekly_pdf.pdf`, `agromet_pdf.pdf`, `drought_pdf.pdf`, `twentyfour_pdf.pdf`) and WFP PRISM (`https://prism.lka.wfp.org/`). No open machine-readable historical station CSV/API is available.
- **Draft Request:** [`meteorology-department-data-request.md`](file:///d:/ClimateGuard%20AI/docs/research/official-reference-data/meteorology-department-data-request.md) (`NOT_SUBMITTED`).

### 4.3 National Building Research Organisation (`nbro.gov.lk`, `realtimerainfallmap.nbri.lk`)
- **Verified Status:** `https://www.nbro.gov.lk/index.php?lang=en` (`HTTP 200`); `https://realtimerainfallmap.nbri.lk/` (`HTTP 200`, embedding `https://server.nbri.lk/api/cache/embed/map/script.js`).
- **Contacts & Divisions:**
  - **Head Office:** 99/1, Jawatta Road, Colombo 05; **Director General (Acting):** `Dr. H. A. G. Jayathissa` (`+94 112 505 149`, Fax `+94 112 502 611`, general `+94 112 081 721 / 734`).
  - **Landslide Research & Risk Management Division (LRRMD):** `article&id=21&Itemid=175`.
  - **District Offices (`article&id=188&Itemid=184`):** **Ratnapura** (`Mr. Abhitha Wanasundara`, New Town, Rathnapura) and **Kalutara** (`Mr. M. V. N. Dhanushka`, No 24, Gangarama Rd, Kalutara, `034-2228651`).
- **Open Data Gap:** `Landslide Maps` (`id=25`) and `Landslide Hazard Zonation Mapping` (`id=48`) expose `1:50,000` and `1:10,000` preview tile viewers for districts including `Rathnapura` and `Kaluthara`, without GIS vector/raster downloads or historical landslide point inventories.
- **Draft Request:** [`nbro-data-request.md`](file:///d:/ClimateGuard%20AI/docs/research/official-reference-data/nbro-data-request.md) (`NOT_SUBMITTED`).

### 4.4 Geological Survey and Mines Bureau (`gsmb.gov.lk`)
- **Verified Status:** `gsmb.gov.lk` (`HTTP 200` across `id=141` Maps, `id=148` Library Collections, `id=150` Sale Services, `id=167` Exploration Area Maps, and `id=108` Contact).
- **Contacts:** `569, Epitamulla Road, Pitakotte, Sri Lanka` | **Email:** `info@gsmb.gov.lk` | **Tel:** `+94-11-2886289 / +94-112 886290` | **Fax:** `+94 (0)11 288 6273` | **Hotline:** `1921`.
- **Catalog & Access:** Publishes `21` `1:100,000` Provisional Geology sheets (`22` in library index), `1:50,000` Quaternary Kalutara (Sheet 73 – 2012), `1:250,000` Geology South-West Quadrant (2016), and Geochemical Atlas Sheet 20 (Rakwana–Tangalla, 2016). Maps are distributed via physical/institutional purchase (`Sale Services`, `id=150`) with no open GIS download.
- **Draft Request:** [`gsmb-data-request.md`](file:///d:/ClimateGuard%20AI/docs/research/official-reference-data/gsmb-data-request.md) (`NOT_SUBMITTED`).

### 4.5 Disaster Management Centre (`dmc.gov.lk`, `desinventar.lk:8081`)
- **Verified Status:** `dmc.gov.lk` (`HTTP 200`); `com_dmcreports` (`HTTP 200`) spans **2,266+ pages** (`limitstart=22650`), archiving `Water_level_&_Rainfall_*.pdf`, `Situation_Report_on_*.pdf`, and advisories from at least **2018 through 2026**.
- **DesInventar.lk Node Check:** `http://www.desinventar.lk:8081/DesInventar/results.jsp?countrycode=sl` returned `HTTP 200` (`526,012` bytes, `144,175 hits`, no `CommunicationsException` on default landing), **however**, passing GET date filters (`fechai=2020-01-01&fechaf=2026-12-31`) was ignored (`144,175 hits` unchanged) because DesConsultar relies on stateful JSP session queries. Thus, automated reliable `2020–2026` bulk extraction remains blocked pending institutional DMC export.
- **Contacts:**
  - **Head Office:** 120/2, Vidya Mawatha, Colombo 07 | **DG:** `MajorGen Sampath Kotuwegoda ndc IG(Retd.)` (`dg@dmc.gov.lk`, `+94 11 2136103`)
  - **Mitigation Research & Development:** `Mr. H.D.G. Priyantha` (`directormrd@dmc.gov.lk`, `+94 11 2136141`); `Mrs. Chathuri Gamage` (`ad.mitigation@dmc.gov.lk`)
  - **RTI Information Officer:** `Mr. Pradeep Kodippili`, Director (Awareness)
  - **DDMCUs:** **Ratnapura** (`Mr. S.H.M. Manjula`, `ratnapura@dmc.gov.lk`, `+94 452 222 991`); **Kalutara** (`Lt Col T.V.N. De Saa`, `kalutara@dmc.gov.lk`, `+94 342 222 912`).
- **Draft Request:** [`dmc-data-request.md`](file:///d:/ClimateGuard%20AI/docs/research/official-reference-data/dmc-data-request.md) (`NOT_SUBMITTED`).

---

## 5. International Authenticated Datasets (Part G)

| Dataset | Provider & Endpoint | Temporal Span & Resolution | Kalu Ganga AOI Grid & Size Estimate | Auth & Licence Requirements |
|---|---|---|---|---|
| **NASA GPM IMERG V07 Daily Final (`GPM_3IMERGDF.07`)** | NASA GES DISC (`gpm1.gesdisc.eosdis.nasa.gov/opendap/GPM_L3/GPM_3IMERGDF.07/`) | `2000-06-01` to near-present (~3.5m lag); `0.10°` (`~11.1 km`), Daily `00:00–23:59 UTC` | AOI (`79.90..80.70 E`, `6.40..6.95 N`) = **`8 × 6 = 48` pixels/day**; OPeNDAP subset `< 15 MB` total for `2000–2026` (vs. ~350 GB full global `.nc4` archive) | Earthdata Login (`urs.earthdata.nasa.gov`), authorize `NASA GES DISC DATA ARCHIVE` app, configure `~/_netrc` or `EARTHDATA_TOKEN` |
| **Copernicus CEMS GloFAS Historical (`cems-glofas-historical`)** | ECMWF EWDS (`ewds.climate.copernicus.eu/api/retrieve/v1/processes/cems-glofas-historical/execution`) | `1979-01-01` to `2026-11-25` (`v4.0` / `v5.0` LISFLOOD); `0.05°` (`~5.5 km`), Daily `dis24` (m³/s) | AOI (`79.90..80.70 E`, `6.40..6.95 N`) = **`16 × 11 = 176` pixels/day**; area-subset NetCDF `~25–60 MB` for `1979–2026` | EWDS account, accept `CEMS-FLOODS` licence in EWDS web UI, configure `~/.cdsapirc` (`url` + `key`) or `CDSAPI_KEY`; must verify `upArea` routing alignment |

---

## 6. Newly Acquired Public Official Reference Samples

Saved under [`data/raw/official_reference/`](file:///d:/ClimateGuard%20AI/data/raw/official_reference/) and indexed in [`official-reference-portal-samples-manifest.json`](file:///d:/ClimateGuard%20AI/data/manifests/official_reference/official-reference-portal-samples-manifest.json):
- `meteo_content.json` (`22,705` bytes, SHA-256 `6defa83de3b4833ba0ea8ae5ce0a2caacccd6a9a330cb32f6fa5501d56e64939`)
- `dmc_water_level_2026_sample.pdf` (`200,206` bytes, SHA-256 `943d4f436eae6361d5b525e1138a0cb399a2605355cf4fdc9321b5d461626526`)
- `dmc_situation_report_2026_sample.pdf` (`462,240` bytes, SHA-256 `d3bf855931c3dc67dd67a544ad0d0f447d0626beb1107d1dac03c6209345a0c6`)

---

## 7. Scientific Reconciliation & Evaluation Methodologies

### 7.1 CHIRPS v3.0 (`rnl` & `sat`) vs. Dept of Meteorology Rain Gauges *(Evaluation Only — No Calibration)*
1. **Observation-Window Alignment:** Dept of Meteorology daily rainfall ends at **08:30 SLST (03:00 UTC)** of the following day, whereas CHIRPS v3.0 daily grids represent nominal calendar days (`rnl` via ERA5, `sat` via IMERG Late V07). Single-day comparisons must test both `lag-0` and `lag-1` / `2-day` and `3-day` rolling sums (`P3d`) to avoid false timing mismatches.
2. **Spatial Extraction:** Extract bilinear and nearest-neighbor `0.05°` CHIRPS pixel series at verified station coordinates (`Ratnapura`, `Kalutara`, `Agalawatta`, `Pelmadulla`), keeping `rnl` and `sat` strictly separate.
3. **Diagnostic Metrics:** Compute Pearson `r`, Bias (`%`), RMSE (`mm/day`), and extreme-event contingency scores (`POD`, `FAR`, `CSI` at `>= 50 mm/day` and `>= 100 mm/day`) — strictly for **error characterization**, never silently rescaling raw CHIRPS files.

### 7.2 DMC `2020–2026` Situation Reports vs. UNDRR DesInventar (`1974–2019`) *(No Auto-Append)*
1. **Schema Difference:** UNDRR DesInventar (`countrycode=lka`) stores **one DataCard per hazard-DSD-event** (`1974–2019`), whereas DMC Situation Reports are **cumulative daily/sub-daily snapshots** during ongoing emergencies.
2. **Deduplication Protocol:** Before any `2020–2026` record is added to an analysis table, daily situation snapshots must be grouped by `(District, DSD, Hazard, Flood/Monsoon Episode Window)` and reconciled to peak/final episode totals rather than summing daily cumulative rows.
3. **Name Harmonization:** Map DSD/GND names through the canonical HDX `cod-ab-lka` lookup table (handling the 4 verified transliteration variants such as `Rathnapura`/`Ratnapura`, `Kaluthara`/`Kalutara`).

---

## 8. Gap Priority Matrix & Recommended Next Actions

| Priority | Gap | Impact on ClimateGuard AI | Recommended Action |
|---|---|---|---|
| **P0 (Critical)** | Irrigation Dept hydrometric data (`Ratnapura`, `Ellagawa`, `Millakanda`, `Putupaula`) | Required for any calibrated flood-stage or discharge validation | Complete `[PLACEHOLDER]` fields & submit `REQ-01` (`irrigation-department-data-request.md`) |
| **P0 (Critical)** | NBRO historical landslide inventory & `1:10k`/`1:50k` hazard zonation | Required to replace DSD-level DesInventar proxies for slope-scale landslide validation | Complete `[PLACEHOLDER]` fields & submit `REQ-03` (`nbro-data-request.md`) |
| **P1 (High)** | Dept of Meteorology daily `08:30 SLST` rain gauges | Required to quantify CHIRPS `rnl`/`sat` & IMERG V07 orographic bias | Complete `[PLACEHOLDER]` fields & submit `REQ-02` (`meteorology-department-data-request.md`) |
| **P1 (High)** | DMC post-2019 structured disaster table (`2020–2026`) | Closes 2020–2026 event gap without PDF-scraping duplication | Complete `[PLACEHOLDER]` fields & submit `REQ-05` (`dmc-data-request.md`) |
| **P1 (High)** | GSMB `1:100k` & `1:50k` Sheet 73 geology maps | Replaces `NOT_SCIENTIFICALLY_SUITABLE` GLiM `0.5°` layer | Complete `[PLACEHOLDER]` fields & submit `REQ-04` (`gsmb-data-request.md`) |
| **P2 (Medium)** | NASA IMERG V07 & Copernicus GloFAS Historical | Independent satellite precipitation cross-check & LISFLOOD discharge comparison | User configures `~/_netrc` (`EARTHDATA_TOKEN`) and `~/.cdsapirc` (`CEMS-FLOODS` licence), then runs AOI subset downloads |

*(Tracker: [`institutional-request-tracker.csv`](file:///d:/ClimateGuard%20AI/docs/research/official-reference-data/institutional-request-tracker.csv) — all 5 requests currently `NOT_SUBMITTED`.)*
