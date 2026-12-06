# Ground-Truth Data Integration Acceptance Criteria and Schemas

**Document Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Scope:** Mandatory quality gates and canonical integration schemas for institutional ground-truth datasets prior to any scientific validation or model calibration in ClimateGuard AI.  
**Rule:** A received dataset enters `RECEIVED_NOT_VALIDATED` status and **must not** be treated as scientifically validated until all 10 acceptance criteria pass.

---

## 1. Minimum Data Acceptance Criteria (All Datasets)

| # | Criterion | Mandatory Acceptance Gate |
|---|---|---|
| 1 | **Source Authenticity** | Received directly from official institutional channel or verified cryptographic/portal checksum; SHA-256 recorded in manifest. |
| 2 | **Provenance & Metadata** | Complete station/survey/map-sheet metadata, instrument/datum history, and collection methodology documented. |
| 3 | **Coordinate Reference System** | Explicit CRS (`EPSG:4326` WGS84 or `EPSG:32644` / Kandawala `EPSG:5235` with documented datum transformation); zero unverified coordinate guesses. |
| 4 | **Spatial Coverage** | Verified intersection with Kalu Ganga basin (`Ratnapura`, `Ellagawa`, `Millakanda`, `Putupaula`, or Ratnapura/Kalutara districts) without distorting boundary-straddling units. |
| 5 | **Temporal Coverage** | Explicit ISO-8601 timestamps with timezone (`+05:30` SLST or UTC) and observation-window convention (e.g., `08:30 SLST` 24h accumulation vs. `00:00 UTC`). |
| 6 | **Units & Conventions** | Explicit SI/hydrological units (`mm`, `m`, `m³/s`, `°`); zero implicit unit conversions (`ft` vs `m`, `in` vs `mm`). |
| 7 | **Missingness & Quality Flags** | Original QC/trace/missing flags preserved verbatim; missing entries stored as `null`/`NaN` (**never** coerced to `0.0`). |
| 8 | **Duplicate Handling** | Exact timestamp/station/event duplicates flagged and adjudicated via deterministic rules without silent deletion. |
| 9 | **Data Licensing** | Explicit written academic/research or RTI reuse terms recorded; restricted datasets excluded from public redistribution. |
| 10 | **Reproducibility** | Deterministic ingestion script + automated pytest QA suite verifying counts, units, CRS, missingness, and SHA-256 hashes. |

---

## 2. Canonical Integration Schemas (Preserving Original Identifiers, Timestamps, Units & Flags)

### 2.1 Rain Gauge Observations (`rain_gauge_observations`)
```json
{
  "station_id": "string (official Meteo ID)",
  "station_name": "string",
  "latitude_wgs84": "float | null",
  "longitude_wgs84": "float | null",
  "elevation_m": "float | null",
  "original_timestamp": "string (e.g. 2017-05-26T08:30:00+05:30)",
  "observation_window_hours": "int (24 or 1)",
  "rainfall_value": "float | null",
  "original_unit": "string (mm)",
  "trace_flag": "bool",
  "original_qc_flag": "string | null",
  "source_institution": "Department of Meteorology, Sri Lanka",
  "data_tier": "measured"
}
```

### 2.2 River Water-Level Observations (`river_stage_observations`)
```json
{
  "gauge_id": "string (official Irrigation Dept ID)",
  "station_name": "string (e.g. Ratnapura, Ellagawa, Millakanda, Putupaula)",
  "latitude_wgs84": "float | null",
  "longitude_wgs84": "float | null",
  "zero_gauge_datum_m_msl": "float | null",
  "original_timestamp": "string (ISO-8601 +05:30)",
  "water_level_value": "float | null",
  "original_unit": "string (m or ft)",
  "water_level_m": "float | null (converted only with documented factor)",
  "minor_flood_level_m": "float | null",
  "major_flood_level_m": "float | null",
  "original_qc_flag": "string | null",
  "source_institution": "Department of Irrigation, Sri Lanka",
  "data_tier": "measured"
}
```

### 2.3 River Discharge Observations (`river_discharge_observations`)
```json
{
  "gauge_id": "string",
  "original_timestamp": "string (ISO-8601 +05:30)",
  "discharge_value": "float | null",
  "original_unit": "string (m3/s)",
  "measurement_method": "string (rated_curve | acoustic_doppler | current_meter)",
  "rating_curve_id": "string | null",
  "rating_curve_valid_from": "string | null",
  "original_qc_flag": "string | null",
  "source_institution": "Department of Irrigation, Sri Lanka",
  "data_tier": "measured"
}
```

### 2.4 Flood Event Footprints (`flood_event_footprints` — GeoJSON Feature)
```json
{
  "event_id": "string (official source ID)",
  "hazard_type": "string (riverine_flood | flash_flood | pluvial_urban_flood)",
  "event_start_date": "string (YYYY-MM-DD)",
  "event_end_date": "string | null",
  "geometry_type": "Polygon | MultiPolygon | Point",
  "crs": "EPSG:4326",
  "spatial_precision": "string (surveyed_extent | satellite_sar_verified | gn_polygon)",
  "max_observed_depth_m": "float | null",
  "source_institution": "string (DMC / Irrigation Dept / Survey Dept)",
  "verification_status": "RECEIVED_NOT_VALIDATED"
}
```

### 2.5 Landslide Event Inventories (`landslide_event_inventories`)
```json
{
  "landslide_id": "string (official NBRO ID)",
  "event_date": "string (YYYY-MM-DD | null)",
  "date_precision": "string (exact_day | month_only | estimated)",
  "latitude_wgs84": "float | null",
  "longitude_wgs84": "float | null",
  "geometry_wkt": "string | null (polygon footprint if mapped)",
  "landslide_type": "string (rotational_slide | debris_flow | rockfall | cutting_failure)",
  "trigger_factor": "string (rainfall | anthropogenic_cut | unknown)",
  "associated_rainfall_mm": "float | null",
  "rainfall_window_hours": "int | null",
  "dsd_name": "string",
  "gn_name": "string | null",
  "source_institution": "National Building Research Organisation (NBRO)",
  "verification_status": "RECEIVED_NOT_VALIDATED"
}
```

### 2.6 Official Warning Records (`official_warning_records`)
```json
{
  "bulletin_id": "string (official agency bulletin/serial)",
  "issuing_authority": "string (DMC | NBRO | Irrigation Dept | Dept of Meteorology)",
  "hazard_type": "string (flood | landslide | heavy_rain)",
  "warning_level": "string (original agency level, e.g. LEVEL_2_AMBER, Major Flood)",
  "issued_at": "string (ISO-8601 +05:30)",
  "valid_until": "string | null",
  "affected_districts": ["string"],
  "affected_dsds": ["string"],
  "source_url_or_pdf": "string",
  "is_official_warning": true,
  "data_tier": "official_advisory"
}
```

### 2.7 Geological Spatial Layers (`geological_spatial_layers` — GeoJSON Feature)
```json
{
  "feature_id": "string",
  "map_sheet_id": "string (e.g. Sheet 73 Kalutara, 1:100k Provisional)",
  "map_scale": "string (1:50000 | 1:100000 | 1:250000)",
  "lithology_code": "string",
  "lithology_description": "string",
  "structural_feature_type": "string | null (fault | lineament | foliation | null)",
  "crs": "EPSG:4326",
  "source_institution": "Geological Survey and Mines Bureau (GSMB)",
  "licence_terms": "string"
}
```
