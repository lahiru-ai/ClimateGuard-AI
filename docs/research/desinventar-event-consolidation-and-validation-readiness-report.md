# DesInventar Historical Event Consolidation and Validation Readiness Audit Report

**Report Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Study Area:** Kalu Ganga Research Area (Ratnapura & Kalutara Districts)  
**Consolidation Module:** [`desinventar_event_consolidation.py`](file:///d:/ClimateGuard%20AI/backend/src/features/desinventar_event_consolidation.py)  
**Output Dataset:** [`desinventar_event_grouping_research.json`](file:///d:/ClimateGuard%20AI/data/processed/desinventar/desinventar_event_grouping_research.json)  
**QA Suite:** [`test_desinventar_event_consolidation.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_desinventar_event_consolidation.py)

---

## 1. Executive Summary

Investigation of all **`2,300`** DesInventar records (`2,298` valid dates, `2` invalid dates; `1,014` spatially eligible) demonstrates that **neither `serial` codes nor `(event_date, event_type)` pairs are verified physical event identifiers**:
- The **`306`** `serial` codes (`63` among eligible records) are **hazard-year campaign/batch codes** (`67` reused across multiple rows, `61` spanning multiple dates, `39` spanning both districts; e.g., `FL2008` = `457` rows across `17` dates).
- The **`677`** `(event_date, event_type)` episodes (`293` among eligible records) include **`31`** episodes where multiple distinct `serial` codes appear on the same `(event_date, event_type)` and **`86`** dates where multiple hazard types co-occur (e.g., `FLOOD` + `LANDSLIDE`).

A conservative, non-destructive event-grouping proposal partitions all `2,300` records into **`682`** evidence-classified groups (`100%` record conservation, zero auto-merging of uncertain records). While the dataset supports **descriptive historical analysis** and **exploratory rainfall-event association** (`READY_WITH_LIMITATIONS`), it is **`NOT_READY`** for independent event-based model validation and **`BLOCKED`** for spatial and temporal holdout validation.

---

## 2. Episode & Serial-Code Reconstruction

| Metric | All Valid-Date (`2,298` Rows) | Spatially Eligible (`1,014` Rows) | Finding |
|---|---:|---:|---|
| **Unique `(event_date, event_type)` Episodes** | **`677`** | **`293`** | `443` singleton episodes; `234` multi-row episodes |
| **Unique `serial` Codes** | **`306`** | **`63`** | `0` missing `serial` codes |
| **Singleton `serial`s (1 row)** | `239` | — | Only `1` DataCard carries the serial |
| **Reused Multi-Row `serial`s** | **`67`** | — | Account for `2,059` of `2,298` valid-date rows |
| **`serial`s Spanning Multiple Dates** | **`61`** | — | e.g. `RA2005` (`35` dates), `RA2008` (`33` dates), `FL2008` (`17` dates) |
| **`serial`s Spanning Multiple Event Types** | **`0`** | — | Prefix encodes hazard (`FL`, `LA`, `RA`, `UF`, `LS`) |
| **`serial`s Spanning Multiple Districts** | **`39`** | — | Shared across Ratnapura & Kalutara |
| **Episodes with `>1` `serial` Code** | **`31`** | — | Same `(event_date, event_type)` carries multiple serials |
| **Multi-Hazard Co-Occurrence Dates** | **`86`** | — | Distinct hazard types recorded on the same calendar date |

---

## 3. Conservative Event-Grouping Proposal (`682` Groups, `2,300` Records)

*(Classifications describe **evidence quality**, not certainty about physical event identity.)*

| Group Confidence Class | Groups | Subtype(s) | Records | Rationale & Unresolved Questions |
|---|---:|---|---:|---|
| **`CONFIRMED_SOURCE_LINK`** | **`446`** | `singleton_date_type_record` (`443`), `exact_impact_signature_duplicate_link` (`3`) | `449` (`443` + `6`) | `443` unique `(event_date, event_type)` singletons + `3` exact impact-signature duplicate pairs (`duplicate_review_flag=True`). Duplicate pairs require DMC clerical confirmation before removal. |
| **`POSSIBLE_SHARED_EVENT`** | **`182`** | `same_date_type_serial_and_district` | — | Multiple sub-district DataCards share `(event_date, event_type, serial, district)`. Sub-DSD physical continuity vs. separate convective cells remains unverified. |
| **`SAME_DATE_TYPE_ONLY`** | **`52`** | `cross_district_same_date_type`, `multi_serial_same_date_type` | — | Records share `(event_date, event_type)` across districts or different `serial` codes; date+type alone cannot confirm a single physical event. |
| **`UNRESOLVED`** | **`2`** | `invalid_calendar_date` | `2` | `2005-02-30` and `2001-04-31` require DDMCU/DMC source date verification. |
| **Total** | **`682`** | — | **`2,300`** | `100%` of original record IDs, spatial classes, and coordinates preserved. |

---

## 4. Validation Readiness Assessment

| Validation / Research Level | Readiness Status | Justification & Required Institutional Data |
|---|---|---|
| **1. Descriptive Historical Analysis** | **`READY_WITH_LIMITATIONS`** | Supports seasonal/district/DSD descriptive summaries when `2000s` reporting bias (`86.19%`) and DataCard pseudo-replication (`3.46×`) are explicitly disclosed. |
| **2. Rainfall-Event Association Analysis** | **`READY_WITH_LIMITATIONS`** | `1,006` `rnl` and `950` `sat` eligible records (`293` episodes) support exploratory screening, limited by `0.05°` (~5.5 km) CHIRPS smoothing and GN polygon uncertainty (`123` boundary-crossing). |
| **3. Independent Event-Based Model Validation** | **`NOT_READY`** | Requires deduplicated physical event footprints, Department of Meteorology daily rain gauges, Department of Irrigation river stage/discharge, and NBRO landslide inventories. |
| **4. Spatial Validation** | **`BLOCKED`** | Only `6` of `2,300` records (`0.26%`, all `2007–2008`) have verified inside-basin point coordinates; `99.43%` lack GPS coordinates. |
| **5. Temporal Holdout Validation** | **`BLOCKED`** | `86.19%` of eligible records fall in the `2000s`, only `38` in `2010s`, and `0` in `2020–2026` (`desinventar.lk` HTTP 500). |

---

## 5. Quality Assurance Results

Executed `python -m pytest tests/test_desinventar_event_consolidation.py -v`: **`4 passed in 0.12s`**:
- `test_exact_reproduction_of_counts_and_record_conservation` — **PASSED** (`2,300` records conserved across `682` groups; `677` all / `293` eligible episodes)
- `test_serial_code_integrity_and_multi_serial_episodes` — **PASSED** (`306` / `63` serials, `67` reused, `61` multi-date, `31` multi-serial episodes)
- `test_grouping_consistency_duplicates_and_unresolved` — **PASSED** (`446` `CONFIRMED_SOURCE_LINK`, `182` `POSSIBLE_SHARED_EVENT`, `52` `SAME_DATE_TYPE_ONLY`, `2` `UNRESOLVED`)
- `test_spatial_preservation_no_fabricated_coords_and_determinism` — **PASSED** (`13` original non-null coordinates only, spatial classes preserved, deterministic JSON match)

No prediction models were trained, and no flood or landslide risk-engine weights or thresholds were modified.
