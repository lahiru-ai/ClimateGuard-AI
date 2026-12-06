# Institutional Ground-Truth Data Request Templates (DRAFTS ONLY)

**Status:** **DRAFT TEMPLATES — DO NOT SEND WITHOUT AUTHORIZATION**  
**Prepared:** `2026-12-05`  
**Project:** ClimateGuard AI (Non-commercial, open-source disaster risk research prototype for Sri Lanka)  
**Study Area:** Kalu Ganga Basin (`79.90°E–80.70°E, 6.40°N–6.95°N`, Ratnapura & Kalutara Districts)

> [!IMPORTANT]
> These are draft research request templates only. Replace bracketed `[Applicant Name / Institution / Contact]` placeholders before formal submission. Do not imply official endorsement or operational deployment.

---

## 1. Department of Meteorology, Sri Lanka (Draft Request)

**To:** The Director General / Climate & Data Request Division, Department of Meteorology, Sri Lanka  
**Subject:** Research Data Request — Historical Daily (`08:30 SLST`) and Sub-Daily Rain Gauge Observations for the Kalu Ganga Basin (`1981–Present`)

Dear Sir/Madam,

We are conducting an academic/open-source hydrological and disaster-risk research study (**ClimateGuard AI**) focused on flood and landslide screening in the **Kalu Ganga Basin** (Ratnapura and Kalutara Districts). Currently, our prototype relies on gridded satellite/reanalysis rainfall estimates (CHIRPS v3.0 `0.05°` and Open-Meteo NWP), which cannot be bias-corrected or validated without physical rain-gauge observations.

We respectfully request access to the following datasets for non-commercial research validation:
1. **Stations:** Ratnapura, Kalutara, Agalawatta/Palindanuwara, Pelmadulla, Balangoda, Eheliyagoda, and any additional synoptic, agro-meteorological, or rain-gauge stations within or adjacent to `79.90°E–80.70°E, 6.40°N–6.95°N`.
2. **Variables & Period:** Daily `08:30 SLST` rainfall (`mm/day`) from **`1981-01-01` to present** (and sub-daily/hourly rainfall if available for major flood years `2003`, `2016`, `2017`, `2018`, `2021`, `2024`).
3. **Required Metadata & QC:** Station IDs, WGS84 coordinates, elevation (`m`), operational start/end dates, trace (`T`) conventions, missing-data codes, and quality-control flags.
4. **Preferred Format:** `CSV` (or Excel) with original timestamps and units preserved.

Please advise on applicable academic/research data fees, licensing terms, and attribution requirements.

Sincerely,  
`[Applicant Name, Title, Affiliation, Email, Phone]`

---

## 2. Department of Irrigation, Sri Lanka (Draft Request)

**To:** The Director General / Hydrology & Disaster Management Division, Department of Irrigation, Sri Lanka  
**Subject:** Research Data Request (Academic / RTI) — Kalu Ganga River Stage, Discharge, Rating Curves, and Official Basin GIS (`2003–Present`)

Dear Sir/Madam,

For the **ClimateGuard AI** hydrological research prototype studying flood hazard in the **Kalu Ganga Basin**, we currently lack physical hydrometric observations and must rely on unvalidated candidate HydroSHEDS geometry and uncalibrated provisional indices.

We respectfully request the following datasets for non-commercial scientific validation:
1. **Gauging Stations:** **Ratnapura**, **Ellagawa**, **Millakanda**, and **Putupaula** (plus any upstream tributary gauges in Kalu Ganga).
2. **Variables & Period:** Daily and sub-daily river water-level (`m` or `ft`) and rated discharge (`m³/s`) from **`2003-01-01` to present** (or longest continuous archive).
3. **Metadata & Thresholds:** Surveyed WGS84 gauge coordinates, zero-gauge datums (`m MSL`), stage-discharge rating curves (with effective dates), historical changes to Minor/Major/Critical flood thresholds, and QC/missing flags.
4. **Official GIS Layers:** Surveyed Kalu Ganga watershed boundary and mainstem/tributary river centerline shapefiles/GeoJSON (`EPSG:4326` or `EPSG:32644`).
5. **Preferred Formats:** `CSV` for hydrometric time series; `Shapefile` or `GeoJSON` for GIS boundaries.

Please let us know the formal procedure (including RTI Form `RTI_01` if applicable) and academic licensing terms.

Sincerely,  
`[Applicant Name, Title, Affiliation, Email, Phone]`

---

## 3. National Building Research Organisation — NBRO (Draft Request)

**To:** The Director, Landslide Research & Risk Management Division (LRRMD), National Building Research Organisation (NBRO)  
**Subject:** Research Data Request — Historical Landslide Inventory and `1:10,000` / `1:50,000` Hazard Zonation GIS for Ratnapura & Kalutara

Dear Sir/Madam,

Our research team is developing **ClimateGuard AI**, an open-source disaster-risk research prototype covering the **Kalu Ganga Basin** (Ratnapura and Kalutara Districts). Our current historical event archive (UNDRR DesInventar) contains only `326` landslide records (`99.43%` without exact GPS coordinates and ending in `2019`), which prevents slope-scale scientific validation.

We respectfully request access for non-commercial academic research to:
1. **Historical Landslide Inventory:** Verified landslide event records in **Ratnapura and Kalutara Districts** (multi-decade to present), including event date (and date precision), WGS84 coordinates or mapped failure polygons, failure type, trigger classification (rainfall vs. cut-slope/anthropogenic), and associated gauge rainfall if recorded.
2. **Hazard Zonation GIS:** `1:10,000` and/or `1:50,000` Landslide Hazard Zonation GIS layers for Ratnapura and Kalutara, along with classification methodology and completeness notes.
3. **Preferred Formats:** `CSV`, `GeoJSON`, or `Shapefile` (`EPSG:4326`).

We strictly separate NBRO informational criteria from our prototype outputs and will adhere to all NBRO data-use, confidentiality, and attribution conditions.

Sincerely,  
`[Applicant Name, Title, Affiliation, Email, Phone]`

---

## 4. Disaster Management Centre — DMC (Draft Request)

**To:** The Director (Mitigation, Research & Development) / RTI Officer, Disaster Management Centre (DMC), Sri Lanka  
**Subject:** Research Data Request — Post-2019 Disaster Incident Records (`2020–2026`) and DesInventar Reconciliation for Ratnapura & Kalutara

Dear Sir/Madam,

As part of the **ClimateGuard AI** open-source research project focusing on **Ratnapura and Kalutara Districts** (Kalu Ganga Basin), we have audited the public `1974–2019` UNDRR DesInventar export (`2,300` hydro-meteorological records). We identified three critical gaps that prevent temporal holdout validation: (a) absence of **`2020–2026`** structured records (the national `desinventar.lk` query endpoint returned server errors), (b) `507` records with ambiguous or unresolved GN/locality names, and (c) `3` potential duplicate-signature record pairs.

We respectfully request:
1. **Post-2019 Incident Records (`2020-01-01` to `2026-present`):** Structured `CSV`/`Excel` export of flood, landslide, heavy-rain, and subsidence incidents in **Ratnapura and Kalutara Districts** (with DSD/GND names, GPS coordinates if recorded, impact counts, and source references).
2. **Historical Situation Reports & Bulletins:** Structured metadata or archive access for `2020–2026` daily situation reports covering Kalu Ganga.
3. **Reconciliation Metadata:** Clarification on DesInventar `serial` campaign codes and duplicate-handling conventions.

Please advise on RTI/research submission requirements and licensing terms.

Sincerely,  
`[Applicant Name, Title, Affiliation, Email, Phone]`

---

## 5. Geological Survey and Mines Bureau — GSMB (Draft Request)

**To:** The Director General / Cartography & Geology Information Unit, Geological Survey and Mines Bureau (GSMB), Sri Lanka  
**Subject:** Research Data / Map Purchase Request — `1:100,000` Provisional Geology Sheets and `1:50,000` Kalutara Sheet 73 GIS for Kalu Ganga Basin

Dear Sir/Madam,

We are conducting landslide and hydrological susceptibility research in the **Kalu Ganga Basin** (Ratnapura and Kalutara Districts, `79.90°E–80.70°E, 6.40°N–6.95°N`) under the **ClimateGuard AI** project. Our audit confirmed that global `0.5°` lithological datasets (GLiM v1.0) are scientifically unsuitable for basin-scale slope stability research.

We respectfully inquire about purchasing or obtaining academic research access to:
1. **`1:100,000` Provisional Geological Map Series** sheets covering the Kalu Ganga Basin (Ratnapura, Avissawella/Horana, Rakwana/Alutgama, Balangoda, and adjacent sheets).
2. **`1:50,000` Quaternary Geology Map — Kalutara Sheet 73 (2012)** and **`1:250,000` South-West Quadrant Geology (2016)**.
3. **Preferred Formats:** Vector GIS (`Shapefile` / `GeoJSON` / `FileGDB`) or georeferenced `GeoTIFF` with lithology, fault/lineament attributes, CRS metadata, and academic licensing terms.

Please advise on availability, pricing, and formal order/MoU procedures.

Sincerely,  
`[Applicant Name, Title, Affiliation, Email, Phone]`
