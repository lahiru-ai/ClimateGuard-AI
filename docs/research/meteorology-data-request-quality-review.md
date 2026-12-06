# Department of Meteorology Data Request — Quality Review Report

**Review Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Package Reviewed:**
- [`meteorology-data-request-final-draft.md`](file:///d:/ClimateGuard%20AI/docs/research/meteorology-data-request-final-draft.md)
- [`meteorology-station-verification-register.csv`](file:///d:/ClimateGuard%20AI/docs/research/meteorology-station-verification-register.csv)
- [`meteorology-data-request-submission-checklist.md`](file:///d:/ClimateGuard%20AI/docs/research/meteorology-data-request-submission-checklist.md)

---

## 1. Technical Requirements & Verification Summary

- **Requested Observations (`1981–present`, or actual available period):** Daily rainfall (`mm/day`), sub-daily rainfall (hourly or finer if available), timestamps & time zone, `08:30 SLST` (`03:00 UTC`) daily convention, measurement units, instrument details, QC flags, missing-data/trace codes, operating periods, relocation history, and historical corrections/revisions.
- **Station Separation:** [`meteorology-station-verification-register.csv`](file:///d:/ClimateGuard%20AI/docs/research/meteorology-station-verification-register.csv) strictly separates project reference points (`KG-RAT`, `KG-KAL`, `KG-PEL`, `KG-KUR`, `KG-ELA`) and DSD/locality names (`Agalawatta / Palindanuwara`, `Balangoda`, `Eheliyagoda`) from verified physical meteorological station coordinates and official station IDs (none verified locally).
- **Scientific Framing:** Explicitly states ClimateGuard AI is an academic research prototype (not an official warning service) and explains why CHIRPS v3.0 (`0.05°`) requires comparison against physical gauges.

---

## 2. Unverified Information & Remaining Placeholders

- **Unverified Institutional Details:** Official WMO/Department of Meteorology station IDs, physical gauge coordinates & CRS, elevations (`m MSL`), operating periods, relocation history, instrument types, QC/missing-data codes, sub-daily availability, and active email routing (`meteo.gov.lk`).
- **Remaining Applicant Placeholders:** `[YYYY-MM-DD]`, `[APPLICANT_FULL_NAME]`, `[APPLICANT_ROLE / ACADEMIC_PROGRAM]`, `[RESEARCH_INSTITUTION / AFFILIATION]`, `[APPLICANT_EMAIL]`, `[APPLICANT_PHONE]`, `[SUPERVISOR_NAME_AND_TITLE]`, `[SUPERVISOR_EMAIL]`, `[APPLICANT_SIGNATURE]`.

---

## 3. Final Human-Review Readiness

- **Status:** **`READY_FOR_HUMAN_REVIEW`** (`NOT_SUBMITTED`). No emails were sent, no institutional endorsement is claimed, and no existing datasets or risk models were modified.
