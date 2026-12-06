# REQ-IRR-2026-01: Department of Irrigation — Submission-Ready Data Request

> **REVIEW STATUS:** `READY_FOR_USER_REVIEW — NOT_SUBMITTED`  
> **Original Draft Preserved:** [`irrigation-department-data-request-final-draft.md`](../irrigation-department-data-request-final-draft.md)  
> **Mandatory User Actions Before Sending:**  
> 1. Replace all `REQUIRES_USER_INPUT` / `[PLACEHOLDER]` applicant fields below (including postal address, date, and signature).  
> 2. Verify current incumbent and active submission channel/email on `https://www.irrigation.gov.lk/` (or attach RTI Form `RTI_01_english.pdf` if submitting via RTI).  
> 3. Attach [`irrigation-station-verification-register.csv`](../irrigation-station-verification-register.csv).  
> 4. Do **not** claim university approval or institutional endorsement unless formally documented.

---

**Date:** `[YYYY-MM-DD]`

**To:**  
The Director General of Irrigation  
*(Attention: Hydrology & Disaster Management Division / Geo-informatics Branch)*  
Department of Irrigation, Sri Lanka  
P.O. Box 1138, Bauddhaloka Mawatha, Colombo 07  
*(Portal: `https://www.irrigation.gov.lk/` — confirm current incumbent and submission email prior to dispatch)*

**From:**  
`[APPLICANT_FULL_NAME]`  
`[DEPARTMENT_OR_PROGRAMME]`  
`[UNIVERSITY_AND_FACULTY]` *(or state "Independent Researcher" if submitting without formal institutional affiliation)*  
Postal Address: `[APPLICANT_POSTAL_ADDRESS]`  
Email: `[APPLICANT_EMAIL]` | Telephone: `[APPLICANT_PHONE]`  
*(Academic Supervisor, if applicable: `[SUPERVISOR_NAME_AND_TITLE]`, `[SUPERVISOR_EMAIL]`)*

**Subject:** Request for Historical Hydrometric Observations, Station Metadata, Rating Curves, Flood-Stage Threshold Documentation, and Official GIS Layers — Kalu Ganga Basin (Non-Commercial Academic Research: ClimateGuard AI)

---

Dear Madam / Sir,

I am writing to respectfully request access to historical hydrological observations, station metadata, and official spatial reference layers for the **Kalu Ganga Basin** (Ratnapura and Kalutara Districts) in support of **ClimateGuard AI**, an academic/research software prototype examining flood and landslide risk screening.

**Important Clarification:** ClimateGuard AI is strictly an experimental research prototype and **is not an official government or public flood-warning service**. It does not issue public alerts or replace official hydrological bulletins, forecasts, or emergency directives issued by the Department of Irrigation, the Disaster Management Centre (DMC), or the National Building Research Organisation (NBRO).

At present, our research relies on coarse candidate hydrography (HydroSHEDS) and gridded satellite/reanalysis rainfall estimates (CHIRPS v3.0 and Open-Meteo NWP). Independent scientific validation of flood-stage behavior and hydrological indicators is not possible without authoritative ground observations and official spatial boundaries from the Department of Irrigation.

### Priority Stations & Geographic Scope

We kindly request data for the following four priority stations in the **Kalu Ganga Basin** (and any other active or historical hydrometric stations in the basin or wider national network where readily releasable), noting that we do not assume every variable listed below is measured at every station:

1. **Ratnapura** (Kalu Ganga)
2. **Ellagawa** (Kalu Ganga)
3. **Millakanda** (Kuda Ganga tributary)
4. **Putupaula** (Kalu Ganga)

*(Note: Our project currently holds only approximate locality coordinates and unverified project-held flood-stage values without gauge zero datums or official station IDs, and therefore seeks authoritative confirmation from the Department.)*

### Requested Data Specifications (**2003–Present**, or Actual Available Coverage)

We respectfully request confirmation of actual coverage and, where available:

1. **River Observations (`2003–present`, or longest available period):**
   - Water level / river stage time series and river discharge measurements (`m³/s`, where rated or directly measured).
   - Observation timestamps with explicit time zone (`Asia/Colombo`, `+05:30`) and observation intervals (daily, hourly, or sub-hourly).
   - Explicit measurement units (`m`, `ft`, `m³/s`), missing-data codes, and quality-control (QC) flags.
2. **Gauge Metadata:**
   - Official station names and Department/HMIS station identifiers.
   - Surveyed physical gauge coordinates and Coordinate Reference System (CRS).
   - Gauge zero / reference datum (`m MSL`), units, measurement methods, operating periods, and station relocation history.
3. **Hydrological & Spatial Documentation:**
   - Stage–discharge rating curves and revision history with effective dates.
   - Official flood-stage thresholds (Alert, Minor, Major, Critical), definitions, units, and historical threshold revisions.
   - Official Kalu Ganga river network and watershed GIS boundaries, if available.

### Preferred File Formats & Flexibility
- **Observations & Metadata:** `CSV` (preferred) or `XLSX`.
- **GIS Layers:** `GeoJSON`, `GeoPackage`, or `Shapefile` (with CRS metadata).
- **Technical Documentation:** `PDF` or structured tables.
- If full-period or sub-daily records are unavailable, we gratefully welcome **available subsets, summary tables, or alternative institutional formats**.

### Confidentiality, Licensing & Non-Commercial Research Use
- We do **not** request any personal, confidential, or security-sensitive information.
- All received datasets will be used **strictly for non-commercial academic/research validation**, stored securely without public raw redistribution, and will preserve original timestamps, units, and QC flags.
- We kindly ask the Department to advise on applicable **licensing terms, RTI/institutional endorsement procedures, or fees**, and we will formally acknowledge the **Department of Irrigation, Sri Lanka** in all resulting research outputs.

Thank you very much for your time, guidance, and consideration.

Yours faithfully,

`[APPLICANT_SIGNATURE]`  
`[APPLICANT_FULL_NAME]`  
`[DEPARTMENT_OR_PROGRAMME]`  
`[UNIVERSITY_AND_FACULTY]`
