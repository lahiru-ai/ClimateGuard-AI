# REQ-NBRO-2026-01: NBRO (LRRMD) — Submission-Ready Data Request

> **REVIEW STATUS:** `READY_FOR_USER_REVIEW — NOT_SUBMITTED`  
> **Original Draft Preserved:** [`nbro-landslide-data-request-final-draft.md`](../nbro-landslide-data-request-final-draft.md)  
> **Mandatory User Actions Before Sending:**  
> 1. Replace all `REQUIRES_USER_INPUT` / `[PLACEHOLDER]` applicant fields below (including postal address, date, and signature).  
> 2. Verify current Director General / LRRMD Director incumbent and active submission email/procedure on `https://www.nbro.gov.lk/`.  
> 3. Attach [`nbro-landslide-inventory-requirements.csv`](../nbro-landslide-inventory-requirements.csv).  
> 4. Do **not** claim university approval or institutional endorsement unless formally documented.

---

**Date:** `[YYYY-MM-DD]`

**To:**  
The Director General  
*(Attention: Director, Landslide Research and Risk Management Division — LRRMD)*  
National Building Research Organisation (NBRO)  
99/1, Jawatta Road, Colombo 05  
*(Portal: `https://www.nbro.gov.lk/` — confirm current incumbent and submission email prior to dispatch)*

**From:**  
`[APPLICANT_FULL_NAME]`  
`[DEPARTMENT_OR_PROGRAMME]`  
`[UNIVERSITY_AND_FACULTY]` *(or state "Independent Researcher" if submitting without formal institutional affiliation)*  
Postal Address: `[APPLICANT_POSTAL_ADDRESS]`  
Email: `[APPLICANT_EMAIL]` | Telephone: `[APPLICANT_PHONE]`  
*(Academic Supervisor, if applicable: `[SUPERVISOR_NAME_AND_TITLE]`, `[SUPERVISOR_EMAIL]`)*

**Subject:** Request for Historical Landslide Inventory, Hazard Zonation GIS (`1:10,000` / `1:50,000`), and Technical Documentation — Kalu Ganga Basin, Ratnapura & Kalutara Districts (Non-Commercial Academic Research: ClimateGuard AI)

---

Dear Sir / Madam,

I am writing to respectfully request access to historical landslide records, hazard-zonation GIS layers, and technical documentation for **Ratnapura and Kalutara Districts** (prioritizing the **Kalu Ganga Basin**, plus wider national layers if releasable) in support of **ClimateGuard AI**, an academic/research software prototype studying rainfall, terrain, and historical landslide evidence.

**Important Clarification:** ClimateGuard AI is strictly an experimental academic research prototype and **is not an official warning service**. It does not issue public evacuation orders or replace official landslide early warnings issued by the National Building Research Organisation (NBRO) or the Disaster Management Centre (DMC). In our prototype, NBRO's published rainfall alert guidelines are strictly separated as informational reference criteria and are explicitly distinguished from provisional, uncalibrated research model indicators.

Currently, our research relies on gridded satellite/NWP rainfall estimates (CHIRPS v3.0 and Open-Meteo, which are **not** physical ground observations), Copernicus DEM GLO-30 terrain derivatives (`30 m`), and UNDRR DesInventar (`1974–2019`), where `99.43%` of records lack verified GPS coordinates. Independent slope-scale susceptibility and event validation is not possible without authoritative landslide ground-truth records from NBRO (LRRMD).

### Requested Datasets & Technical Specifications (Longest Available Period)

1. **Historical Landslide Inventory (Ratnapura & Kalutara, prioritizing Kalu Ganga Basin):**
   - Landslide event identifiers, event dates/times (with date-precision notes), and verified coordinates or mapped footprints with Coordinate Reference System (CRS).
   - District, Divisional Secretariat Division (DSD), and Grama Niladhari (GN) division identifiers.
   - Landslide classification/failure type (e.g., rotational/translational slide, debris flow, rockfall, cutting failure) and trigger classification (rainfall-triggered natural failure vs. anthropogenic/cut-slope).
   - Inventory completeness, collection methodology, quality-control (QC) flags, and positional accuracy/uncertainty notes.
2. **Susceptibility & Hazard-Zonation GIS Layers:**
   - NBRO Landslide Hazard Zonation maps (`1:10,000` and `1:50,000` digital GIS layers) for Ratnapura and Kalutara Districts (noting that public web preview tiles are not downloadable authoritative GIS datasets).
   - Susceptibility classifications, legends, definitions, technical methodologies, publication/revision dates, and spatial accuracy notes.
3. **Event Rainfall & Technical Documentation:**
   - Event-associated rainfall observations, antecedent rainfall criteria, official threshold applicability/revision history, NBRO rain-gauge metadata (IDs, coordinates, operating periods, if releasable), and investigation reports for major Kalu Ganga episodes.

### Preferred File Formats & Flexibility
- **Inventories & Tables:** `CSV` or `XLSX`.
- **Spatial & Zonation Layers:** `GeoTIFF`, `GeoPackage`, `GeoJSON`, or `Shapefile` (with CRS metadata).
- **Methodologies, Legends & Reports:** `PDF`.
- We do **not** request personal victim/household data; anonymized event locations and physical attributes are sufficient, and we gratefully welcome **available subsets or alternative institutional formats**.

### Confidentiality, Licensing & Non-Commercial Research Use
- All received datasets will be used **strictly for non-commercial academic/research validation** subject to NBRO's conditions, stored securely without public raw redistribution, and will preserve original identifiers, timestamps, and QC flags.
- We kindly ask NBRO to advise on **licensing terms, MoU/institutional letter requirements, or fees**, and we will formally acknowledge **NBRO (LRRMD)** in all resulting research outputs.

Thank you very much for your time, guidance, and consideration.

Yours faithfully,

`[APPLICANT_SIGNATURE]`  
`[APPLICANT_FULL_NAME]`  
`[DEPARTMENT_OR_PROGRAMME]`  
`[UNIVERSITY_AND_FACULTY]`
