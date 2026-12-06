# REQ-MET-2026-01: Department of Meteorology — Submission-Ready Data Request

> **REVIEW STATUS:** `READY_FOR_USER_REVIEW — NOT_SUBMITTED`  
> **Original Draft Preserved:** [`meteorology-data-request-final-draft.md`](../meteorology-data-request-final-draft.md)  
> **Mandatory User Actions Before Sending:**  
> 1. Replace all `REQUIRES_USER_INPUT` / `[PLACEHOLDER]` applicant fields below (including postal address, date, and signature).  
> 2. Verify current incumbent, active data-request email, and academic fee schedule on `https://www.meteo.gov.lk/`.  
> 3. Attach [`meteorology-station-verification-register.csv`](../meteorology-station-verification-register.csv).  
> 4. Do **not** claim university approval or institutional endorsement unless formally documented.

---

**Date:** `[YYYY-MM-DD]`

**To:**  
The Director General of Meteorology  
*(Attention: Data Request / Climate & Research Division)*  
Department of Meteorology, Sri Lanka  
383, Bauddhaloka Mawatha, Colombo 07  
*(Portal: `https://www.meteo.gov.lk/` — confirm current incumbent and active data-request email prior to dispatch)*

**From:**  
`[APPLICANT_FULL_NAME]`  
`[DEPARTMENT_OR_PROGRAMME]`  
`[UNIVERSITY_AND_FACULTY]` *(or state "Independent Researcher" if submitting without formal institutional affiliation)*  
Postal Address: `[APPLICANT_POSTAL_ADDRESS]`  
Email: `[APPLICANT_EMAIL]` | Telephone: `[APPLICANT_PHONE]`  
*(Academic Supervisor, if applicable: `[SUPERVISOR_NAME_AND_TITLE]`, `[SUPERVISOR_EMAIL]`)*

**Subject:** Request for Historical Rain-Gauge Observations and Station Metadata — Kalu Ganga Basin, Ratnapura & Kalutara Districts (Non-Commercial Academic Research: ClimateGuard AI)

---

Dear Sir / Madam,

I am writing to respectfully request access to historical rainfall observations and station metadata for **Ratnapura and Kalutara Districts** (focusing on the **Kalu Ganga Basin**, and wider Sri Lanka stations if available) in support of **ClimateGuard AI**, an academic/research software prototype investigating rainfall, flood, and landslide evidence.

**Important Clarification:** ClimateGuard AI is strictly an experimental research prototype and **is not an official forecasting or public early-warning service**. It does not issue public alerts or replace official weather forecasts and advisories issued by the Department of Meteorology, the Disaster Management Centre (DMC), or the National Building Research Organisation (NBRO).

Currently, our research relies on gridded satellite/reanalysis rainfall estimates (CHIRPS v3.0 `0.05°` RNL and SAT, `1981–2026`) and numerical weather model outputs (Open-Meteo NWP). Our recent national audit shows substantial daily divergence between satellite-disaggregated (`SAT`) and reanalysis-disaggregated (`RNL`) extreme rainfall frequencies over Sri Lanka's wet zone. Because gridded products smooth localized orographic rainfall and rely on pentadal disaggregation, they cannot be bias-corrected or scientifically validated without physical rain-gauge observations from the Department of Meteorology.

### Priority Stations & Geographic Scope

We kindly request observations for stations relevant to **Ratnapura**, **Kalutara**, and the **Kalu Ganga Basin** (such as **Ratnapura**, **Kalutara**, **Agalawatta / Palindanuwara**, **Pelmadulla**, **Balangoda**, **Eheliyagoda**, **Kuruwita**, **Elapatha**, and any other synoptic, agro-meteorological, or cooperating rain-gauge stations within or adjacent to `79.90°E–80.70°E, 6.40°N–6.95°N`, plus additional national stations if releasable), noting that we do not assume every station records all variables listed below.

### Requested Observations & Metadata (**1981–Present**, or Actual Available Period)

1. **Rainfall Observations (`1981–present`, or longest available period):**
   - **Daily rainfall observations** (`mm/day`) and **sub-daily rainfall** (hourly or finer, if available, especially for major storm episodes).
   - **Observation timestamps and time zone** (`Asia/Colombo`, `+05:30`) with confirmation of the **`08:30 SLST` (`03:00 UTC`)** 24-hour accumulation convention.
   - **Measurement units** (`mm`), **instrument type** (manual gauge vs. tipping-bucket / AWS), **quality-control (QC) flags**, **missing-data / trace (`T`) codes**, and historical corrections/revisions.
2. **Station Metadata:**
   - Official WMO / Department of Meteorology station identifiers and official station names.
   - Physical station coordinates, Coordinate Reference System (CRS), elevation (`m MSL`), operating periods, and station relocation history.

### Preferred File Formats & Flexibility
- **Observations & Metadata:** `CSV` (preferred) or `XLSX`.
- **Documentation (QC codes, observation conventions, relocation notes):** `PDF` or tabular notes.
- If `1981–present` or sub-daily records are unavailable for certain stations, we gratefully welcome **available subsets, daily-only series, or alternative institutional formats**.

### Confidentiality, Licensing & Non-Commercial Research Use
- We do **not** request any personal or confidential information.
- All received datasets will be used **strictly for non-commercial academic/research validation**, stored securely without public raw redistribution, and will preserve original timestamps, units, and QC/missing flags.
- We kindly ask the Department to advise on applicable **data-access procedures, academic/student fee schedules, licensing terms, or institutional letter requirements**, and we will formally acknowledge the **Department of Meteorology, Sri Lanka** in all resulting research outputs.

Thank you very much for your time, guidance, and consideration.

Yours faithfully,

`[APPLICANT_SIGNATURE]`  
`[APPLICANT_FULL_NAME]`  
`[DEPARTMENT_OR_PROGRAMME]`  
`[UNIVERSITY_AND_FACULTY]`
