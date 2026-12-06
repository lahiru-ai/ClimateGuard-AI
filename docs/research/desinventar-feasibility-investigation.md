# ClimateGuard AI: DesInventar Historical Disaster Data Feasibility Investigation

**Investigation Date:** 2026-11-29 (`Asia/Colombo`)  
**Study Area Target:** Kalu Ganga Basin (Ratnapura & Kalutara Districts, Sri Lanka)  
**Mode:** Strictly Read-Only Research & Source Assessment *(Zero downloads, zero dataset ingestion, zero codebase or plan modifications)*

---

## 1. Executive Summary

Direct live read-only inspection of **DesInventar Sri Lanka (`desinventar.lk`)**, the **UNDRR International DesInventar Portal (`desinventar.net`)**, and **Humanitarian Data Exchange (`data.humdata.org`)** shows that the three portals do **not** host identical copies of Sri Lanka's disaster database:

- **Source A (`desinventar.lk` / `http://www.desinventar.lk:8081/DesInventar/main.jsp?countrycode=sl&lang=EN`)** is the most current and complete live database, containing **144,175 DataCards** spanning continuous annual records from **1974 through 2026** (plus isolated `1965`, `1968`, and a `202` year typo), searchable without login down to **17 Ratnapura DSDs** and **14 Kalutara DSDs**, with individual event rows visible in `View data` and individual-event column-configurable export UI links (`report_excel.jsp`, `report_spreadsheet.jsp`) inside its **`Reports` generator** (distinct from `Statistics` aggregate exports). Assigned status: **`EVENT_LEVEL_DATA_VISIBLE_EXPORT_UNVERIFIED`**.
- **Source B (`desinventar.net`, `countrycode=lka`)** hosts an **older static UNDRR mirror** frozen at **1965–2020** (`130,134` DataCards; `1,008` Ratnapura `FLOOD` rows vs. `1,155` on `desinventar.lk`), also exposing individual event rows without triggering downloads. Assigned status: **`EVENT_LEVEL_DATA_VISIBLE_EXPORT_UNVERIFIED`**.
- **Source C (`data.humdata.org`, `disaster-loss-and-damage-dataset-for-sri-lanka`)** is an explicitly **`Archived`** UNDRR snapshot (`Modified: 04 October 2016`, `Time period: 01 October 2015 - 01 October 2015`, `Update frequency: Never`) listing `SriLanka.zip` (`SHP`, `6.2M`), `DI_report-SriLanka.xls` (`11.6M`), and `DataDictionary.docx` (`136.4K`). Assigned status: **`ACCESSIBLE_METADATA_ONLY`** *(third resource's detail page hit a human-verification prompt)*.

**Overall Suitability Recommendation:** **B. `SUITABLE WITH LIMITATIONS`**. Event-level flood and landslide DataCards from `desinventar.lk` appear valuable for **DSD/district-level historical event occurrence backtesting** and evaluation once export execution is verified, **but** major limitations preclude treating them as stand-alone ground truth for calibrated hydrological or `30 m` landslide modeling: (1) the live query server uses plain HTTP on port `8081`, (2) sample inspection found empty `Latitude`/`Longitude` and frequent blank `Location` strings, (3) multiple Ratnapura/Kalutara DSDs extend outside the Kalu Ganga watershed, (4) multi-DSD flooding generates split cards per division, (5) `Event` labels mix `FLOOD`, `FLASH FLOOD`, `URBAN FLOOD`, `HEAVY RAINS`, `LANDSLIDE`, and `CUTTING FAILURE` with inconsistent casing/definitions, and (6) `Reports` file generation was intentionally never executed during this read-only audit.

---

## 2. Investigation Scope and Read-Only Restrictions

This investigation strictly enforced all non-modification constraints:
- **Zero downloads or clicks on download/export buttons:** Neither `SriLanka.zip`, `DI_report-SriLanka.xls`, `report_excel.jsp`, `report_spreadsheet.jsp`, `stats_excel.jsp`, nor `download_base.jsp` was downloaded or triggered.
- **Zero ingestion or workspace alterations:** No files were created under `data/historical/`, no database tables or migrations were created, `DataCatalog` (`backend/src/data/data_catalog.py`), `dataset-acquisition-plan.md`, risk engines, weights, thresholds, APIs, and frontend files remained untouched, and no Git commit/push was executed.
- **Zero automated bulk scraping:** Browser inspection viewed only portal metadata pages, filters, profile counts, `country_profile.jsp` breakdowns, one light scoped query (`Sabaragamuwa` → `Ratnapura` + `FLOOD`), and one sample DataCard (`clave=278`).
- **Bot-check compliance:** When navigating to HDX resource #3's individual detail page triggered an HTTP 405 `"Let's confirm you are human"` challenge (`final_step_59.png`), inspection halted immediately without interacting with the challenge.

---

## 3. Sources Investigated

| ID | Source Name | URLs Inspected | Access Method | Date Accessed |
|---|---|---|---|---|
| **Source A** | DesInventar Sri Lanka (DMC / UNDP) | `https://www.desinventar.lk/` and linked query app `http://www.desinventar.lk:8081/DesInventar/main.jsp?countrycode=sl&lang=EN`, `country_profile.jsp`, `results.jsp`, `showdatacard.jsp?clave=278&nStart=0`, `generator.jsp`, `report.jsp`, `disaster_definition.html` | Interactive read-only browser + web search documentation | `2026-11-29` |
| **Source B** | International DesInventar Portal (UNDRR Sendai) | `https://www.desinventar.net/`, `https://www.desinventar.net/DesInventar/`, `profiletab.jsp?countrycode=lka&continue=y`, `main.jsp?countrycode=lka&lang=EN`, `country_profile.jsp?countrycode=lka&lang=EN`, `download.jsp`, `server.html` | Interactive read-only browser | `2026-11-29` |
| **Source C** | Humanitarian Data Exchange (HDX) | `https://data.humdata.org/dataset/disaster-loss-and-damage-dataset-for-sri-lanka` and resource metadata subpages for `SriLanka.zip` and `DI_report-SriLanka.xls` | Interactive read-only browser | `2026-11-29` |

---

## 4. Website Accessibility Results

### Source A: DesInventar Sri Lanka (`desinventar.lk`)
- **Homepage HTTPS:** `https://www.desinventar.lk/` loaded cleanly (`HTTP 200`, valid HTTPS). The static homepage text misleadingly displays `"last update -30-06-2017"` and `"Database last update -30-04-2017"`, contradicting the active database contents observed inside the query application.
- **Query Application Protocol Constraint:** The portal's link to the DesConsultar query interface directs users to **unencrypted plain HTTP on port `8081`**: `http://www.desinventar.lk:8081/DesInventar/main.jsp` (`DesInventar Open Source Server - Version 9.5.12-2011`). All queries and DataCards ran over `HTTP` on port `8081`.
- **Authentication:** Querying, viewing `View data` rows, inspecting DataCards, viewing profiles/statistics, and opening `Reports` require **no registration or login**. (`"Login for Data Entering"` / `"Administration"` apply only to database maintainers.)
- **Search & View Functionality:** Functional for Province/District/Division/Disaster/Date queries (`1,155` hits across `24` pages returned for `Ratnapura` + `FLOOD`). Embedded Google Maps inside `showdatacard.jsp` fails to render (`"This page can't load Google Maps correctly."`). `Crosstab` / `View map` / `Thematic` GIS controls could not be completed due to tab-state navigation timeout during the browser session (**unverified**).

### Source B: International DesInventar Portal (`desinventar.net`)
- **HTTPS Accessibility:** `https://www.desinventar.net/` and `https://www.desinventar.net/DesInventar/` loaded cleanly over HTTPS (`HTTP 200`).
- **Sri Lanka Database Hosting:** Listed directly under `List of datasets` as **`Sri Lanka`** (`countrycode=lka`) hosted internally on `desinventar.net` (`profiletab.jsp?countrycode=lka&continue=y`, `main.jsp?countrycode=lka&lang=EN`). Separate page `https://www.desinventar.net/server.html` lists Sri Lanka among national/external DesInventar instances. Also exposes `https://www.desinventar.net/DesInventar/download.jsp` (`download_base.jsp?countrycode=lka`) with a `"UNDRR DesInventar Request"` form.
- **Authentication:** Public querying and `View data` (`results.jsp`) require no login; `download.jsp` displays an UNDRR request form (unsubmitted).

### Source C: HDX (`disaster-loss-and-damage-dataset-for-sri-lanka`)
- **Metadata Page Accessibility:** Loaded and rendered full metadata (`HTTP 202` initial response; console logged 2 Mapbox sprite `404` warnings on map widget) with a visible **`Archived`** dataset badge.
- **Resource Metadata Subpages:** Individual `"More information"` pages loaded (`HTTP 200`) for `SriLanka.zip` and `DI_report-SriLanka.xls` (though `SriLanka.zip` preview displayed `"Resource data not found"`). Navigating to the third resource (`DataDictionary.docx`) returned **`HTTP 405`** with a `"Let's confirm you are human"` bot gate, ending further HDX click-through.

---

## 5. Historical Coverage Assessment

Directly observed profile counts and metadata separate database creation, earliest/latest records, and portal snapshot dates:

| Coverage Metric | Source A (`desinventar.lk:8081`, `sl`) | Source B (`desinventar.net`, `lka`) | Source C (`HDX`) |
|---|---|---|---|
| **Database Software / Creation Context** | DesInventar Server `v9.5.12-2011` (DMC / UNDP) | UNDRR Sendai DesInventar mirror | Uploaded to HDX `04 October 2016` |
| **Total DataCards Visible** | **`144,175`** *(observed in `country_profile.jsp`)* | **`130,134`** *(observed in `country_profile.jsp`)* | Unknown *(not downloaded)* |
| **Profile Reported Period** | `202 - 2026` *(includes `202` 3-digit year entry typo)* | `1965 - 2020` | Reported Time Period: `01 Oct 2015 - 01 Oct 2015` |
| **Earliest Recorded Year Observed** | `202` *(1 typo card)*, `1965` *(1)*, `1968` *(1)*; continuous annual series starts **`1974`** *(exact earliest `MM-DD` UNVERIFIED)* | `1965` *(continuous annual rows `1974–2020`; exact `MM-DD` UNVERIFIED)* | **UNKNOWN / NOT VERIFIED** |
| **Latest Recorded Year Observed** | **`2026`** (`2020`: `3,170`; `2021`: `2,228`; `2022`: `2,008`; `2023`: `1,943`; `2024`: `1,862`; `2025`: `1,658`; `2026`: `424` cards; exact latest `MM-DD` UNVERIFIED) | **`2020`** (`150` cards in `2020`; latest `Ratnapura+FLOOD` row displayed was `2019/12/05`) | Metadata Modified: `04 Oct 2016`; resource `DI_report` modified `4 Oct 2016` |
| **Displayed Update Date vs. Reality** | Static homepage says `"30-06-2017"` / `"30-04-2017"`, whereas live DB holds active records through **2026**. No dynamic DB `last_updated` timestamp is displayed inside DesConsultar. | No explicit `"last updated"` timestamp visible; frozen at **2020**. | Dataset Modified: `04 Oct 2016`; Update Frequency: **`Never` (`Archived`)**. |
| **Continuity / Gaps Assessment** | Annual DataCards exist continuously every year `1974–2026` in national totals; however, **per-hazard and per-district year continuity** (e.g., whether pre-2005 Ratnapura/Kalutara flood & landslide cards have under-reporting gaps) was **NOT verified** across all years. | National annual rows continuous `1974–2020`; **stale after 2020** (misses `2021–2026`, i.e., `14,041` fewer cards than Source A). | **Stale (~10+ yr gap):** Misses `2016–2026` including May 2016 and May 2017 Kalu Ganga events. |

**Coverage Limitation Note:** External DesInventar literature ([preventionweb.net](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEfsxzbTIlq8-2qGQsoheXGoHNPPSPYjQTPJDuxOUnco65fp4s3MiMbqqwAuTdVOVWiU2Yx3RmVSVb6unWtCm2147cLeBXIasNqTj1aH6hqPEr7yQGYyitWvVGbJ0-CBKK3MEjBtl4=) / DesInventar historical backfill notes) documents institutional fragmentation pre-2005 (before Sri Lanka's Disaster Management Act No. 13 of 2005 established the DMC), meaning earlier decades relied substantially on retrospective newspaper scans and ad-hoc relief tracking rather than standardized DSD reporting.

---

## 6. Geographic Coverage and Administrative Resolution

### Administrative Hierarchy Observed in Source A (`desinventar.lk:8081`)
1. **Available Filter Tiers:** **Province** (9 provinces, codes `lka001`–`lka009`) → **District** (e.g., `Ratnapura` `lka009001`, `Kalutara`) → **Division (DSD)**.
2. **Verified Kalu Ganga Priority Districts & Divisions:**
   - **Ratnapura District (`Sabaragamuwa`, `lka009001`) — All `17` DSDs visible:** `Eheliyagoda`, `Kuruvita`, `Kiriella`, `Ratnapura`, `Imbulpe`, `Balangoda`, `Opanayaka`, `Pelmadulla`, `Elapatha`, `Ayagama`, `Kalawana`, `Nivithigala`, `Kahawatta`, `Godakawela`, `Weligepola`, `Embilipitiya`, `Kolonna`.
   - **Kalutara District (`Western`) — All `14` DSDs visible:** `Panadura`, `Bandaragama`, `Horana`, `Ingiriya`, `Bulathsinhala`, `Madurawala`, `Millaniya`, `Kalutara`, `Beruwala`, `Dodangoda`, `Mathugama`, `Agalawatta`, `Palindanuwara`, `Walallavita`.
3. **Sub-DSD Resolution (`GN Division` & `Location` & Coordinates):**
   - **GN Division is NOT a query filter** in DesConsultar (`No. of GN divisions affected` and `No. of village affected` exist only as numeric count fields inside Extension tabs).
   - `Location` is free-text and was **blank** in several rows visible in `report.jsp` / DataCards.
   - Sample DataCard (`clave=278`, `Serial: FL2008`, `Ratnapura`) had **`Latitude` and `Longitude` empty**, meaning individual coordinates cannot be assumed present on historical records.
4. **Critical Watershed-Mismatch Constraint:**
   - Querying **`Ratnapura` or `Kalutara` by District includes non-Kalu Ganga watersheds!** For example, `Embilipitiya`, `Kolonna`, `Weligepola`, `Godakawela`, and eastern `Balangoda` in Ratnapura lie largely in the Walawe Ganga / adjacent basins, while northern coastal `Panadura`/`Bandaragama` and southern `Walallavita` in Kalutara extend outside Kalu Ganga into Bolgoda/Bentota basins.
   - Administrative proximity or Ratnapura/Kalutara District tags do **not** verify basin membership. Until official Sri Lanka Survey Dept DSD boundary polygons (`cod-ab-lka` currently `planned`) and an official Irrigation/Survey Dept Kalu Ganga watershed boundary (currently only unverified ~500 m HydroBASINS candidate `MAIN_BAS=4080049010`) are validated and intersected, even DSD-filtered records remain **unverified for strict hydrological basin membership**.
   - **Boundary History Risk:** DesConsultar includes no metadata documenting historical Sri Lankan DSD splits or boundary redefinitions across `1974–2026`; boundary-version drift across five decades remains **UNVERIFIED**.

---

## 7. Event-Level Field Availability Matrix

Evidence reflects direct inspection of `View data` (`results.jsp` — 25 standard columns), `showdatacard.jsp?clave=278&nStart=0` (standard card + 9 extension tabs), and `Reports Generator` (`generator.jsp` — 262 total selectable columns across standard + extension fields) on `desinventar.lk:8081`:

| Field | Availability Status | Directly Observed Details & Caveats |
|---|---|---|
| **Event ID** | **PARTIALLY AVAILABLE** | Database row key `clave` (`showdatacard.jsp?clave=278`) uniquely identifies records in the DB/URL; `Serial` is NOT guaranteed unique across years on `desinventar.lk` (observed non-unique string `FL2008`), whereas Source B (`lka`) displays numeric `Serial` (`143803`). |
| **Event date** | **CONFIRMED AVAILABLE** *(day-level)* | `Date (YMD)` (`YYYY/MM/DD`) plus `Duration (d)` present in DataCards, `View data`, and `Reports`. **No hourly/minute timestamp**; a `202` year entry typo exists in `country_profile.jsp`. |
| **Disaster type** | **CONFIRMED AVAILABLE** | `Event` field across **48** disaster categories (e.g., `FLOOD`, `FLASH FLOOD`, `URBAN FLOOD`, `LANDSLIDE`, `CUTTING FAILURE`). Consistency varies (mixed casing/overlap). |
| **Subtype** | **PARTIALLY AVAILABLE** | Multiple flood/landslide classes serve as de-facto subtypes alongside `Cause` (dropdown/category) and `Description of Cause` free-text; `Magnitude` also exists. |
| **District** | **CONFIRMED AVAILABLE** | `District` name + hierarchical code (`Code - District`, e.g., `lka009001` in Reports) cleanly queryable and exportable. |
| **DSD** | **CONFIRMED AVAILABLE** | `Division` (`17` Ratnapura, `14` Kalutara DSDs) + `Code - Division` selectable in queries and `Reports`. Consistency across 1974–2026 boundary edits unverified. |
| **GN division** | **NOT AVAILABLE** *(as named admin unit)* | **Not a searchable filter or standard named column**; only numeric Extension count `No. of GN divisions affected` (and `No. of village affected`) appears on DataCards/Reports. GN names may occasionally appear informally inside free-text `Location` or `Comments`. |
| **Location description** | **PARTIALLY AVAILABLE** | `Location` free-text column exists in Standard/DataCard/Report schemas, but was frequently **blank** in inspected rows. |
| **Latitude / longitude** | **PARTIALLY AVAILABLE** *(sparsely populated)* | `Latitude` and `Longitude` fields exist on DataCards and in `Reports` selectable columns, **but both were empty on inspected sample DataCard (`clave=278`)**. True fill rate across Ratnapura/Kalutara flood and landslide records is **UNKNOWN / NOT VERIFIED**. |
| **Deaths** | **CONFIRMED AVAILABLE** | `Deaths` numerical field present across Standard view, DataCards, Statistics, and Reports (`Missing` also tracked separately). |
| **Injuries** | **CONFIRMED AVAILABLE** | `Injured` numerical field present across Standard view, DataCards, Statistics, and Reports. |
| **Affected population** | **CONFIRMED AVAILABLE** | Source A exposes `Victims` and `Affected` (`Relocated` and `Evacuated` also separate); Source B (`lka`) labels these `Directly affected` and `Indirectly Affected`. Zero vs. missing conventions unverified in raw export. |
| **Houses damaged** | **CONFIRMED AVAILABLE** | `Houses Damaged` present in Standard view, DataCard `EFFECTS`, and Reports. |
| **Houses destroyed** | **CONFIRMED AVAILABLE** | `Houses Destroyed` present in Standard view, DataCard `EFFECTS`, and Reports. |
| **Economic loss** | **PARTIALLY AVAILABLE** | `Losses $Local` and `Losses $USD` plus agricultural/infrastructure metrics (`Damages in crops Ha.`, `Damages in roads Mts`, `Lost Cattle`) exist in schema; monetary valuation fill completeness across records is unverified. |
| **Source / reference** | **CONFIRMED AVAILABLE** *(in DataCard & Reports)* | `Source` field exists on `showdatacard.jsp` (sample: `EOC/DDMCU/ Ds Office`) and selectable in `Reports`, alongside `GLIDEnumber` & `Comments` (absent from default 25-col `View data` summary table). |
| **Update history** | **PARTIALLY AVAILABLE** | DataCard displays bottom **`By`** and **`Date`** entry/revision metadata; sample `Comments` showed dual date tokens (`20081219/27042010`). Full audit-log change history is **NOT AVAILABLE**. |

---

## 8. Flood and Landslide Classification Assessment

- **Available Categories & Observed DataCard Counts (`country_profile.jsp` on `desinventar.lk:8081`):**
  - *Flood & Hydro-Meteorological Categories:* **`FLOOD`** (`9,713`), **`HEAVY RAINS`** (`2,730`), **`FLASH FLOOD`** (`367`), **`TSUNAMI`** (`88`), **`URBAN FLOOD`** (`46`), **`SURGE`** (`33`), **`CYCLONE & FLOOD`** (`28`), **`TIDAL WAVE`** (`17`).
  - *Landslide & Slope/Subsidence Categories:* **`LANDSLIDE`** (`2,355`), **`CUTTING FAILURE`** (`1,225`), **`ROCK FALL`** (`246`), **`LAND SUBSIDENCE`** (`188`), **`WALL COLLAPSE`** (`112`), **`COASTLINE`** (`83`), **`EARTH SLIP`** (`80`), **`coastal erosion`** (`16`), **`Subsidence`** (`6`), **`RETAINING WF`** (`4`).
- **Documentation & Consistency Findings (`disaster_definition.html` & Profile inspection):**
  - `https://www.desinventar.lk/des_html/definition/disaster_definition.html` (`HTTP 200`) defines `Flood`, `Urban Flood`, `Flash-flood`, `Surge` (both coastal sea surge and inland land surge), `Landslide`, `Rock falls`, and `Land subsidence` — **but leaves `Cutting failures` and `Retaining wall failures` descriptions completely blank**.
  - **Duplicate / fragmented taxonomy:** `LAND SUBSIDENCE` (`188`) and `Subsidence` (`6`) coexist as distinct types, as do `COASTLINE` (`83`) and `coastal erosion` (`16`), and `WALL COLLAPSE` / `RETAINING WF` / `CUTTING FAILURE`.
  - **Physical-Trigger Non-Equivalence:** A `FLOOD` record is **not** guaranteed to be riverine flooding (versus pluvial ponding or poorly drained irrigation/estuarine backwater, and coastal vs. riverine `SURGE` overlap), nor is `CUTTING FAILURE` or `LANDSLIDE` guaranteed to be purely rainfall-triggered without checking `Cause` / `Description of Cause` (human road/hill cutting vs. natural downpour). Conversely, `HEAVY RAINS` (`2,730`) often records flood/slip damages without using the `FLOOD` tag.
  - **Event Splitting vs. Single Hydrological Events:** DesInventar is an **impact-card ("DataCard") inventory** organized by reporting office/DSD rather than hydrological basins. A single Kalu Ganga flood spans multiple Ratnapura and Kalutara DSDs on the same day or consecutive days, creating **multiple DataCards for one meteorological/hydrological event** — so raw DataCard counts do not equal independent physical flood counts.

---

## 9. Export and API Feasibility

Direct inspection on `http://www.desinventar.lk:8081/DesInventar/` clarified the critical export distinction:

| Interface Section | Path (`:8081/DesInventar/...`) | Output Granularity | Filter Controls Supported | Visible Export Links / Formats | Execution Verified? |
|---|---|---|---|---|---|
| **Query & View Data** | `main.jsp` → `results.jsp` | Individual event rows (25 standard columns; links to `showdatacard.jsp?clave=...`) | Date range (`YYYY MM DD`), Disaster type, Province, District, Division (DSD), Cause, Location/Comments text, impact/numeric thresholds | **None** (`View data` HTML pages only; paginated at ~50 rows/page) | Viewing verified (`1,155` hits, 24 pages); no download control exists here |
| **Statistics** | `statistics.jsp` | **Aggregated summary tables ONLY** (counts/losses grouped by region/year/event) | Same query filter state (`Query Definition`) | **`get it as Excel`** (`stats_excel.jsp`), **`CSV`** (`stats_spreadsheet.jsp`) | **NOT event-level** — unsuitable as event training data |
| **Profile** | `country_profile.jsp` | **National/temporal aggregate summary ONLY** | Country profile (`sl` or `lka`) | **`get it as Excel`** (`profile_excel.jsp` / stats equivalent) | **NOT event-level** |
| **Reports Generator** | `generator.jsp` → `report.jsp` | **Individual event-level DataCards / multi-column flat table** (`Available` → `Selected` across **262** Standard + Extension columns including `Code - Province/District/Division`, `Latitude`, `Longitude`, `Location`, `Date`, `Comments`, `Cause`, `Description of Cause`, `Source`, `Magnitude`, `GLIDEnumber`, impacts, `No. of GN divisions affected`) | Driven by active `Query Definition` filters (Year/Date, Disaster type, District, DSD) | **`get it as Excel`** (`report_excel.jsp`), **`CSV`** (`report_spreadsheet.jsp`) | **UI & column selector CONFIRMED; actual file generation/download NOT CLICKED** (read-only rule) |
| **View Map / Thematic / Crosstab** | Map/GIS tabs in DesConsultar | Thematic maps / crosstabs | Filter state | Uninspected (`Crosstab` click error / timeout during browser run) | **UNKNOWN / NOT VERIFIED** |
| **JSON / REST API** | N/A | **No public JSON or REST API** exists (`DesInventar v9.5.12-2011` JSP pages only) | N/A | None | **NOT AVAILABLE** |
| **Source B Bulk Portal** | `desinventar.net/DesInventar/download.jsp` → `download_base.jsp?countrycode=lka` | Bulk database/maps page with UNDRR request form (`1965–2020` mirror) | Country selection (`Sri Lanka`) | Static mirror links behind UNDRR Request form | **Not triggered** (read-only rule; outdated after 2020) |
| **Source C HDX Resources** | `humdata.org/.../disaster-loss-and-damage-dataset-for-sri-lanka` | Static 2015/2016 snapshot (`SriLanka.zip` `6.2M` `SHP`, `DI_report-SriLanka.xls` `11.6M` `XLSX`, `DataDictionary.docx`) | Static full-country archive | Download buttons on HDX resource cards | **Not downloaded** (read-only rule; third resource hit HTTP 405 bot check) |

> **Key Feasibility Takeaway:** Event-level CSV/Excel export on `desinventar.lk` is **architecturally present in the UI** through `Reports` (`generator.jsp` → `report.jsp` → `report_spreadsheet.jsp` / `report_excel.jsp`), **NOT** `Statistics` or `View data`. However, because clicking download links was prohibited, whether `report_spreadsheet.jsp` handles thousands of multi-decade rows without server timeout, encoding corruption, HTML-wrapped `.xls`, or missing `clave` IDs remains **UNVERIFIED (`EVENT_LEVEL_DATA_VISIBLE_EXPORT_UNVERIFIED`)**.

---

## 10. Scientific Data Quality Assessment

1. **Provenance & Source Authority:** Maintained by Sri Lanka's official **Disaster Management Centre (DMC)** with UNDRR/UNDP support (`Source` field cites internal channels like `EOC/DDMCU/ Ds Office`), making institutional provenance credible — yet homepage metadata (`2017`) is neglected and the live server runs unencrypted `HTTP :8081`.
2. **Temporal Coverage:** Strong long span (`1974–2026` continuous annual totals on Source A), **but** vulnerable to historical protocol shifts (pre-2005 newspaper backfill vs. post-2005 DMC reporting; `202` year typo).
3. **Geographic Resolution:** Operational minimum reliable unit is the **DSD** (`17` Ratnapura, `14` Kalutara), NOT GN division or verified point coordinates (`Latitude`/`Longitude` were empty on sampled card `clave=278`; `Location` frequently blank). A single DSD averages ~50–300 km², far coarser than `30 m` Copernicus DEM landslide slopes or floodplain gauge profiles.
4. **Event-Level Completeness:** Unknown row-level completeness across all columns (`Location`, `Latitude`, `Longitude`, `Losses $Local`, `Rainfall recorded (mm)` require full exported file inspection to measure true non-null rates). Zero entries in DesInventar **never** mean "no disaster occurred" (non-reporting ≠ true negative).
5. **Disaster Classification Consistency:** Weak normalization (`48` types, duplicate `LAND SUBSIDENCE`/`Subsidence`, `COASTLINE`/`coastal erosion`, blank definitions for `Cutting failures`/`Retaining wall failures`, `HEAVY RAINS` vs. `FLOOD` ambiguity).
6. **Duplicate-Record Risk:** **High** for catchment-scale flood studies: regional monsoons create multiple DSD cards, secondary update strings appear in `Comments` (`20081219/27042010`), and `Serial` is non-unique (`FL2008`) on `desinventar.lk` (requiring `clave` or `(Date, District, DSD, Event)` grouping).
7. **Missing-Value Transparency:** Pending actual CSV inspection, it is **UNVERIFIED** whether empty UI cells export as blank/NULL or `0` in `report_spreadsheet.jsp` (critical for distinguishing missing losses/fatalities/coordinates from true `0`).
8. **Update Frequency:** Source A is actively maintained through **2026** (`424` cards already in 2026), Source B is **frozen at 2020**, and Source C (HDX) is **Archived / frozen at 2015 (`Never`)**.
9. **Export Reproducibility:** Port `8081` plain HTTP, lack of versioned immutable snapshots/API/checksums, and absence of `clave` inside `Reports` column lists (if `clave` cannot be selected — unverified whether `Reports` includes internal `clave` alongside `Serial`) create reproducibility risks unless archived with SHA-256 manifests at download time.
10. **Suitability for Scientific Validation (Conceptual Separation):**
    - *Historical event evidence & impact records:* **Yes (with caveats)** — documents human/housing impacts and disaster dates/DSDs reported to DMC.
    - *Spatial location evidence:* **DSD-level only** unless `Latitude`/`Longitude` or verified `Location` geocoding completeness is proven > threshold.
    - *Model-training labels / Independent validation:* Suitable for **DSD/district-level flood/landslide incidence backtesting and seasonal timing validation** (strictly paired with causal pre-event rainfall), **NOT** directly usable as exact `30 m` hillside landslide susceptibility point labels or gauge-stage flood labels without NBRO/Irrigation Dept point surveys.

---

## 11. ClimateGuard AI Compatibility Review

Read-only review of [feature_schema.py](file:///d:/ClimateGuard%20AI/backend/src/features/feature_schema.py), [historical_baseline.py](file:///d:/ClimateGuard%20AI/backend/src/data/historical_baseline.py), [flood_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/src/models/flood_risk_engine.py), [landslide_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/src/models/landslide_risk_engine.py), [evaluation.py](file:///d:/ClimateGuard%20AI/backend/src/models/evaluation.py), and [data_catalog.py](file:///d:/ClimateGuard%20AI/backend/src/data/data_catalog.py) identifies six compatibility requirements to resolve before any future ingestion milestone:

1. **Unique Record Identifiers (`Serial` vs. `clave`):** `HistoricalEventRecord.event_id` requires unique IDs, whereas `desinventar.lk` `Serial` (`FL2008`) can repeat. Future ingestion would need a stable composite/source key (`desinventar_sl_<clave>` or deterministic row fingerprint) rather than trusting `Serial`.
2. **Taxonomy & Subtype Normalization:** `HistoricalBaselinePipeline.VALID_DISASTER_TYPES` currently permits only `{"flood", "landslide"}`, discarding distinctions among `FLOOD`, `FLASH FLOOD`, `URBAN FLOOD`, `HEAVY RAINS`, `LANDSLIDE`, `CUTTING FAILURE`, `ROCK FALL`, and `EARTH SLIP`. Safely integrating DesInventar requires retaining raw `Event`, `Cause`, `Description of Cause`, and `GLIDEnumber` alongside normalized categories.
3. **DSD vs. Point Geolocation & Watershed Intersection:** `HistoricalEventRecord` assumes point `latitude`/`longitude` cleanly represent events and uses `district` matching in `FloodRiskEngine`/`LandslideRiskEngine`. Because Ratnapura/Kalutara districts include non-Kalu Ganga DSDs (Walawe/Bolgoda/Bentota basins) and `Latitude`/`Longitude` are sparse, safe integration requires **DSD-level spatial-granularity flags** and **explicit GIS boundary filtering** (acquiring official Sri Lanka Survey Dept DSD polygons such as `cod-ab-lka` and verifying basin overlap rather than using District name alone).
4. **Multi-Card Hydrological Event Deduplication:** `FloodRiskEngine` counts matched `verified_official` event rows (`min(1.0, 0.4 + 0.2 * count)`). Without basin-date event grouping, multi-DSD DataCards from one flood would artificially inflate counts.
5. **Day-Only Dates (`YYYY/MM/DD`) vs. Hourly Features (`Asia/Colombo`):** DesInventar dates carry no hour/minute timestamp and no `river_level_m` field. `HistoricalBaselinePipeline.pair_causal_features_with_event()` would need explicit end-of-prior-day or conservative pre-event day cutoff conventions to avoid intra-day temporal leakage.
6. **Verification Status Discipline:** Mixed DesInventar sources (newspaper backfill vs. DDMCU reports, unverified typos like `year = 202`) must be labelled cleanly (e.g., distinct DesInventar provenance/review tiers) rather than blindly equated with gauge-verified official NBRO/Irrigation events.

---

## 12. Source Comparison

| Criterion | Source A (`desinventar.lk:8081`, `countrycode=sl`) | Source B (`desinventar.net`, `countrycode=lka`) | Source C (`HDX`) |
|---|---|---|---|
| **Status Classification** | `EVENT_LEVEL_DATA_VISIBLE_EXPORT_UNVERIFIED` | `EVENT_LEVEL_DATA_VISIBLE_EXPORT_UNVERIFIED` | `ACCESSIBLE_METADATA_ONLY` |
| **Hosting & Protocol** | DMC / UNDP national server (**HTTPS** homepage → **HTTP port `8081`** query app) | UNDRR global portal (**HTTPS**) | UN OCHA HDX (**HTTPS**; bot-check triggered on 3rd resource metadata) |
| **Update & Record Count** | **144,175 DataCards** (`1974–2026` + `1965/1968/202`) | **130,134 DataCards** (`1965–2020`, frozen mirror) | Metadata `04 Oct 2016`, period `01 Oct 2015`, Update `Never` (`Archived`) |
| **Ratnapura + `FLOOD` Hits** | **1,155 DataCards** | **1,008 DataCards** *(latest shown `2019/12/05`)* | Unknown *(not downloaded)* |
| **Event-Level UI** | Yes (`View data` + `DataCards` + `Reports` export links) | Yes (`View data` + `DataCards`; plus `download_base.jsp` form) | Listed (`SriLanka.zip` SHP + `DI_report-SriLanka.xls` XLSX), unverified inside |
| **Export Mechanism** | `Reports` (`report_excel.jsp`, `report_spreadsheet.jsp`, 262 selectable fields) — *unverified execution* | `download.jsp` (`UNDRR Request` form) / DesConsultar reports — *unverified execution* | Direct file download links (`6.2M`, `11.6M`) — *not clicked* |
| **Recommended Role** | **Primary target** for future feasibility-verified extraction *(newest 1974–2026 coverage)* | **Secondary cross-check** / `1965–2020` mirror | **Cross-check only** (`~2015`-cutoff archive; misses 2016–2026) |

---

## 13. Known Unknowns and Verification Gaps

1. **Actual Export File Behavior:** Because downloads were prohibited, `report_spreadsheet.jsp` (CSV) and `report_excel.jsp` (Excel) have NOT been tested for row-count caps, HTTP timeouts on multi-decade queries, character encoding, blank vs. `0` serialization, or inclusion of the unique `clave` primary key.
2. **Coordinate (`Latitude`/`Longitude`) & `Location` Fill Rates:** Sample DataCard `clave=278` lacked coordinates; exact non-null coordinate rates across all `Ratnapura` and `Kalutara` flood/landslide cards remain **UNKNOWN / NOT VERIFIED**.
3. **Per-District / Per-Year Gaps:** National totals confirm continuity `1974–2026`, **but** exact year-by-year counts specifically for Kalu Ganga DSDs (`17` Ratnapura + `14` Kalutara DSDs) across `FLOOD`, `FLASH FLOOD`, `LANDSLIDE`, and `CUTTING FAILURE` remain unqueried.
4. **GIS / Map Export Tabs (`View map`, `Thematic`, `Crosstab`):** Not completed due to browser timeout on Source A.
5. **Internal File Schema of HDX `DI_report-SriLanka.xls`, `SriLanka.zip`, & `DataDictionary.docx`:** Resource #3's metadata page hit an `HTTP 405` bot check; none of the 3 resources were downloaded.
6. **Exact Historical DSD Boundary Changes (1974–2026):** Whether any Sri Lankan DSD splits or renamings affect older DataCards is **UNVERIFIED**.

---

## 14. Final Recommendation

### Per-Source Classifications (Section 11 Framework)
- **Source A (`desinventar.lk` / `:8081` `sl`):** **`EVENT_LEVEL_DATA_VISIBLE_EXPORT_UNVERIFIED`**
- **Source B (`desinventar.net` `lka`):** **`EVENT_LEVEL_DATA_VISIBLE_EXPORT_UNVERIFIED`**
- **Source C (HDX `disaster-loss-and-damage-dataset-for-sri-lanka`):** **`ACCESSIBLE_METADATA_ONLY`**

### Overall Recommendation: **B. `SUITABLE WITH LIMITATIONS`**

**Justification:** Live inspection proved that DesInventar Sri Lanka (`desinventar.lk`) exposes genuine, actively updated (`1974–2026`, `144,175` DataCards) disaster impact DataCards filterable down to all `17` Ratnapura DSDs and `14` Kalutara DSDs, with a `Reports` column-selection interface capable of formatting event-level Excel/CSV tables. This makes it worthwhile for future **DSD-level historical hazard event backtesting and temporal incidence validation**. However, sparse coordinates, non-Kalu-Ganga DSDs within Ratnapura/Kalutara districts, multi-card basin flood splitting, unstandardized event definitions (`48` types, empty `Cutting failures` glossary), plain-HTTP `:8081` hosting, and untested export execution mean it cannot serve as point-scale landslide truth or flood-stage calibration data.

### Exact Prerequisites Before Authorizing a Separate Acquisition Task
1. **Single Scoped Export Pilot Test (Read-Only / Small Sample):** Authorize one small scoped `Reports` export test (e.g., `Ratnapura` DSD, 1 year of `FLOOD` via `report_spreadsheet.jsp` CSV on `:8081`) to confirm export HTTP completion, encoding, presence of `clave`/unique key, `Latitude`/`Longitude` fill rate, and blank vs. `0` coding.
2. **Acquire Authoritative Administrative & Basin Boundaries First (or in Parallel):** Obtain Sri Lanka DSD polygon boundaries (e.g., `hdx-srilanka-admin-boundaries` / `cod-ab-lka` or Survey Dept) to isolate strictly which Ratnapura/Kalutara DSDs intersect the Kalu Ganga catchment rather than importing Walawe/Bolgoda basin events blindly.
3. **Define Strict Ingestion Guardrails:** Design normalized schema mapping (`FLOOD`/`FLASH FLOOD`/`URBAN FLOOD` vs. `LANDSLIDE`/`CUTTING FAILURE`/`ROCK FALL`), day-only `YYYY-MM-DD` cutoff rules, basin-date clustering to avoid inflating multi-DSD floods, and separate DesInventar review status (`unverified_report` vs. `verified_dsd_report` — distinct from NBRO/Irrigation gauge-verified events).

---

## 15. References and Access Dates

- **DesInventar Sri Lanka Homepage (`2026-11-29`):** `https://www.desinventar.lk/`
- **DesInventar Sri Lanka DesConsultar Query App (`2026-11-29`):** `http://www.desinventar.lk:8081/DesInventar/main.jsp?countrycode=sl&lang=EN`
- **DesInventar Sri Lanka Profile (`2026-11-29`):** `http://www.desinventar.lk:8081/DesInventar/country_profile.jsp?countrycode=sl&lang=EN`
- **DesInventar Sri Lanka Sample DataCard (`2026-11-29`):** `http://www.desinventar.lk:8081/DesInventar/showdatacard.jsp?clave=278&nStart=0`
- **DesInventar Sri Lanka Disaster Definitions (`2026-11-29`):** `https://www.desinventar.lk/des_html/definition/disaster_definition.html`
- **UNDRR International DesInventar Portal & Download Page (`2026-11-29`):** `https://www.desinventar.net/`, `https://www.desinventar.net/DesInventar/`, `https://www.desinventar.net/DesInventar/country_profile.jsp?countrycode=lka&lang=EN`, `https://www.desinventar.net/DesInventar/download.jsp`, `https://www.desinventar.net/server.html`
- **HDX Sri Lanka Dataset Metadata (`2026-11-29`):** `https://data.humdata.org/dataset/disaster-loss-and-damage-dataset-for-sri-lanka`
- **HDX Resource #3 (`DataDictionary.docx`, blocked by HTTP 405 human-check on `2026-11-29`):** `https://data.humdata.org/dataset/disaster-loss-and-damage-dataset-for-sri-lanka/resource/12751158-ba60-4a70-be04-9a409351e27e`
- **ClimateGuard AI Project Compatibility Files Inspected (`2026-11-29`):** [feature_schema.py](file:///d:/ClimateGuard%20AI/backend/src/features/feature_schema.py), [historical_baseline.py](file:///d:/ClimateGuard%20AI/backend/src/data/historical_baseline.py), [flood_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/src/models/flood_risk_engine.py), [landslide_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/src/models/landslide_risk_engine.py), [evaluation.py](file:///d:/ClimateGuard%20AI/backend/src/models/evaluation.py), [data_catalog.py](file:///d:/ClimateGuard%20AI/backend/src/data/data_catalog.py).
