# Institutional Ground-Truth Acquisition Tracker

**Last Updated:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Master Register:** [`institutional-ground-truth-request-register.json`](file:///d:/ClimateGuard%20AI/data/manifests/institutional-ground-truth-request-register.json)  
**Acceptance Criteria:** [`data-integration-acceptance-criteria.md`](file:///d:/ClimateGuard%20AI/docs/research/data-integration-acceptance-criteria.md)

---

## 1. Institution Summaries & Live Status

| Request ID | Institution | Priority | Submission Status | Submission Date | Reference No. | Response Status | Data Received | Validation Status | Request Letter |
|---|---|---|---|---|---|---|---|---|---|
| `REQ-IRR-2026-01` | **Department of Irrigation, Sri Lanka** | `P0` | `NOT_SUBMITTED` | `null` | `null` | `NOT_SUBMITTED` | `NOT_RECEIVED` | `NOT_APPLICABLE` | [`irrigation-department-data-request-final-draft.md`](file:///d:/ClimateGuard%20AI/docs/research/irrigation-department-data-request-final-draft.md) |
| `REQ-MET-2026-01` | **Department of Meteorology, Sri Lanka** | `P0` | `NOT_SUBMITTED` | `null` | `null` | `NOT_SUBMITTED` | `NOT_RECEIVED` | `NOT_APPLICABLE` | [`meteorology-data-request-final-draft.md`](file:///d:/ClimateGuard%20AI/docs/research/meteorology-data-request-final-draft.md) |
| `REQ-NBRO-2026-01` | **National Building Research Organisation (NBRO)** | `P0` | `NOT_SUBMITTED` | `null` | `null` | `NOT_SUBMITTED` | `NOT_RECEIVED` | `NOT_APPLICABLE` | [`nbro-landslide-data-request-final-draft.md`](file:///d:/ClimateGuard%20AI/docs/research/nbro-landslide-data-request-final-draft.md) |

---

## 2. Requested Dataset Categories & Registers

1. **Department of Irrigation (`REQ-IRR-2026-01`):** River water levels, discharge (`m³/s`), rating curves & revisions, gauge datums (`m MSL`), surveyed gauge coords, QC/missing flags, flood-stage threshold history, and official river/watershed GIS (`2003–present`). Register: [`irrigation-station-verification-register.csv`](file:///d:/ClimateGuard%20AI/docs/research/irrigation-station-verification-register.csv).
2. **Department of Meteorology (`REQ-MET-2026-01`):** Daily (`08:30 SLST`) and sub-daily rainfall, WMO/Meteo IDs, physical coords/CRS, instruments, operating/relocation history, QC/trace/missing codes, and historical revisions (`1981–present`). Register: [`meteorology-station-verification-register.csv`](file:///d:/ClimateGuard%20AI/docs/research/meteorology-station-verification-register.csv).
3. **NBRO — LRRMD (`REQ-NBRO-2026-01`):** Historical landslide inventory (Ratnapura & Kalutara), `1:10,000`/`1:50,000` hazard zonation GIS, event-linked rainfall & threshold revisions, monitoring station metadata, and investigation reports. Register: [`nbro-landslide-inventory-requirements.csv`](file:///d:/ClimateGuard%20AI/docs/research/nbro-landslide-inventory-requirements.csv).

---

## 3. Pre-Submission Checklist

- [ ] Populate `[PLACEHOLDER]` applicant name, affiliation, contact details, date, and signature in all 3 final draft letters.
- [ ] Verify current institutional incumbents and active submission emails/RTI desks on `irrigation.gov.lk`, `meteo.gov.lk`, and `nbro.gov.lk`.
- [ ] Attach corresponding station/requirements CSV registers to each submission.
- [ ] Record actual `submission_date`, `submission_channel`, `official_reference_number`, and `follow_up_date` (+14 days) in `institutional-ground-truth-request-register.json` upon sending.

*(Detailed per-institution checklists: [`irrigation-data-request-submission-checklist.md`](file:///d:/ClimateGuard%20AI/docs/research/irrigation-data-request-submission-checklist.md), [`meteorology-data-request-submission-checklist.md`](file:///d:/ClimateGuard%20AI/docs/research/meteorology-data-request-submission-checklist.md), [`nbro-data-request-submission-checklist.md`](file:///d:/ClimateGuard%20AI/docs/research/nbro-data-request-submission-checklist.md).)*

---

## 4. Follow-Up History & Data Receipt Log

| Date | Request ID | Event / Action | Outcome / Notes |
|---|---|---|---|
| `2026-12-05` | `ALL` | Initialized centralized register and tracker | All 3 packages `READY_FOR_HUMAN_REVIEW`; status `NOT_SUBMITTED`. |

---

## 5. Response Handling Protocol

| Response Scenario | Required Action |
|---|---|
| **No Response (after +14 days)** | Update `response_status` to `NO_RESPONSE_FOLLOWUP_SENT`; send polite follow-up citing `official_reference_number` or submit via formal RTI channel (`RTI_01`). |
| **Request Acknowledgement** | Update `response_status` to `ACKNOWLEDGED`; record `official_reference_number` and assigned division/officer. |
| **Data Access Denied** | Update `response_status` to `DENIED`; record exact reason (fee, security, MoU, scope) and evaluate RTI appeal or narrower academic scope. |
| **Partial Data Received** | Set `data_received_status` to `PARTIAL_RECEIVED`, `dataset_validation_status` to `RECEIVED_NOT_VALIDATED`; log missing stations/years in `outstanding_information`. |
| **Licensing Restrictions** | Record exact licence terms in source manifest; enforce `private/restricted` storage (no public redistribution or API exposure). |
| **Unexpected File Format** | Preserve raw received file untouched; write a deterministic parser script without altering original timestamps, units, or missing codes. |
| **Missing Metadata** | Hold dataset at `RECEIVED_NOT_VALIDATED`; issue targeted clarification request for CRS, datum, or QC flag definitions before scientific use. |
| **Corrupt or Incomplete Dataset** | Set `dataset_validation_status` to `REJECTED_CORRUPT_OR_INCOMPLETE`; preserve checksum evidence and request clean re-export from agency. |

---

## 6. Mandatory Dataset Receipt & Validation Workflow

Every received institutional dataset **must** follow this exact sequence before any model calibration or validation:
1. **Preserve Original Form:** Store raw files read-only under `data/raw/institutional/<agency>/` without modifying content.
2. **Generate Source Manifest:** Create a JSON manifest recording `source_institution`, `request_id`, `receipt_date`, `official_reference_number`, and `license_terms`.
3. **Compute SHA-256 Hash:** Record cryptographic SHA-256 checksums for every received file.
4. **Preserve Original Semantics:** Keep original units, timestamps/time zones (`+05:30` / `08:30 SLST`), and QC/missing flags intact (`null`/`NaN`, never `0.0`).
5. **Enforce `RECEIVED_NOT_VALIDATED`:** Dataset remains `RECEIVED_NOT_VALIDATED` until all 10 gates in [`data-integration-acceptance-criteria.md`](file:///d:/ClimateGuard%20AI/docs/research/data-integration-acceptance-criteria.md) and automated `pytest` QA checks pass.
