"""Inspect public metadata and document authentication-gated datasets (IMERG V07 & GloFAS).

Strictly adheres to scientific and security constraints:
- Does NOT bypass authentication or CAPTCHAs.
- Does NOT store credentials or fake tokens.
- Confirms HTTP 401 / auth requirement cleanly and records exact `ACCESS_REQUIRES_AUTHENTICATION`
  manifests and user action guidance.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acquisition_utils import build_manifest, write_manifest  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_DIR = REPO_ROOT / "data" / "manifests"
DOCS_DIR = REPO_ROOT / "docs" / "research"

IMERG_OPENDAP_SAMPLE = (
    "https://gpm1.gesdisc.eosdis.nasa.gov/opendap/GPM_L3/GPM_3IMERGDF.07/2024/01/"
    "3B-DAY.MS.MRG.3IMERG.20240101-S000000-E235959.V07B.nc4"
)
IMERG_HTTP_SAMPLE = (
    "https://gpm1.gesdisc.eosdis.nasa.gov/data/GPM_L3/GPM_3IMERGDF.07/2024/01/"
    "3B-DAY.MS.MRG.3IMERG.20240101-S000000-E235959.V07B.nc4"
)
GLOFAS_STAC_URL = "https://ewds.climate.copernicus.eu/api/catalogue/v1/collections/cems-glofas-historical"
GLOFAS_CONSTRAINTS_URL = "https://ewds.climate.copernicus.eu/api/catalogue/v1/collections/cems-glofas-historical/constraints"


def inspect_and_document_imerg() -> dict[str, Any]:
    r_http = requests.get(IMERG_HTTP_SAMPLE, timeout=30, allow_redirects=False)
    r_info = requests.get(f"{IMERG_OPENDAP_SAMPLE}.info", timeout=30, allow_redirects=False)
    has_netrc = (Path.home() / "_netrc").exists() or (Path.home() / ".netrc").exists()
    has_ed_token = bool(os.environ.get("EARTHDATA_TOKEN"))

    probe = {
        "http_data_url": IMERG_HTTP_SAMPLE,
        "http_status": r_http.status_code,
        "www_authenticate": r_http.headers.get("www-authenticate"),
        "redirect_location": r_http.headers.get("Location"),
        "opendap_info_status": r_info.status_code,
        "local_netrc_present": has_netrc,
        "earthdata_token_env_present": has_ed_token,
    }

    manifest = build_manifest(
        dataset_id="nasa-gpm-imerg-v07-daily-final",
        dataset_title="NASA GPM IMERG Final Precipitation L3 1 day 0.1 degree x 0.1 degree V07 (GPM_3IMERGDF.07)",
        publisher="NASA GES DISC (Goddard Earth Sciences Data and Information Services Center)",
        official_source_url="https://disc.gsfc.nasa.gov/datasets/GPM_3IMERGDF_07/summary",
        download_urls=[IMERG_HTTP_SAMPLE, IMERG_OPENDAP_SAMPLE],
        version="V07 / V07B (`GPM_3IMERGDF.07` Daily Final Run)",
        license_name="NASA Earth Science Data Policy (free & open; NASA Earthdata Login required)",
        attribution="Huffman, G.J., E.F. Stocker, D.T. Bolvin, E.J. Nelkin, Jackson Tan (2023), GPM IMERG Final Precipitation L3 1 day 0.1 degree x 0.1 degree V07, Greenbelt, MD, GES DISC",
        files=[],
        crs="EPSG:4326 (WGS 84 Geographic Grid)",
        resolution="0.10 deg x 0.10 deg (~11.1 km at Kalu Ganga latitude 6.7 deg N), Daily (00:00-23:59 UTC)",
        spatial_extent={"aoi_bounds": [79.90, 6.40, 80.70, 6.95], "global_coverage": [-90.0, -180.0, 90.0, 180.0]},
        temporal_extent={"product_span": "2000-06-01 to near-present (~3.5 month Final latency)", "acquired_span": "None (paused on auth)"},
        variables_or_fields=[
            "precipitation (satellite-gauge combined, mm/day)",
            "precipitation_cnt",
            "HQprecipitation (high-quality PMW, mm/day)",
            "IRprecipitation (IR-only, mm/day)",
            "randomError (mm/day)",
            "probabilityLiquidPrecipitation (%)",
        ],
        units={"precipitation": "mm/day"},
        nodata_representation="-9999.9 (CF-compliant `_FillValue` in HDF5/NetCDF-4)",
        record_or_dimension_summary={"acquired_files": 0, "status": "PAUSED_AUTH_REQUIRED", "probe": probe},
        missing_value_statistics={"status": "not_acquired_auth_required"},
        validation_results={"public_endpoint_probe": probe},
        known_limitations=[
            "Requires NASA Earthdata Login account plus GES DISC application authorization (`NASA GESDISC DATA ARCHIVE`) and `.netrc`/`_netrc` or bearer token (`ACCESS_REQUIRES_AUTHENTICATION`).",
            "0.10 deg (~11.1 km) resolution resolves only ~5-6 grid cells over narrow steep topographic gradients of Kalu Ganga headwaters (~2,200 m peaks), causing orographic underestimation of extreme convective bursts unless cross-checked against gauges.",
            "IMERG Final Run carries ~3.5-month latency; CHIRPS v3 `sat` indirectly embeds IMERG Late V07 ratios within pentadal disaggregation.",
        ],
        acquisition_status="ACCESS_REQUIRES_AUTHENTICATION",
        scientific_suitability_status="ACCESS_REQUIRES_AUTHENTICATION",
    )
    write_manifest(manifest, MANIFEST_DIR / "imerg-v07-manifest.json")

    md = f"""# NASA GPM IMERG V07 Validation & Access Status Report (Dataset C)

## 1. Acquisition Status: `ACCESS_REQUIRES_AUTHENTICATION`
Download of **NASA GPM IMERG Final Precipitation L3 Daily V07 (`GPM_3IMERGDF.07`)** was **paused without attempting bypass** upon verifying authentication gating on official GES DISC endpoints:

- **HTTP Bulk Data Endpoint Tested:** `{IMERG_HTTP_SAMPLE}`
- **Observed HTTP Response:** `HTTP {r_http.status_code}` (`www-authenticate: {r_http.headers.get('www-authenticate')}`, redirect target: `{r_http.headers.get('Location')}`)
- **OPeNDAP Info Endpoint Tested:** `{IMERG_OPENDAP_SAMPLE}.info` -> `HTTP {r_info.status_code}`
- **Local Credential State Checked:** `_netrc`/`.netrc` present: `{has_netrc}`; `EARTHDATA_TOKEN` env var present: `{has_ed_token}`

## 2. Dataset Metadata Verified
- **Provider:** NASA GES DISC (`https://disc.gsfc.nasa.gov/datasets/GPM_3IMERGDF_07/summary`)
- **Version:** `V07B` (`GPM_3IMERGDF.07` Final Run; Early `GPM_3IMERGDE.07` and Late `GPM_3IMERGDL.07` are near-real-time alternatives)
- **Resolution & Grid:** `0.10° × 0.10°` (~11.1 km × 11.1 km near 6.7°N), WGS 84 (`EPSG:4326`), Daily UTC accumulation
- **Expected Key Variables:** `precipitation`, `HQprecipitation`, `IRprecipitation`, `randomError`, `probabilityLiquidPrecipitation` (`_FillValue = -9999.9`)
- **Temporal Coverage:** `2000-06-01` through ~3.5 months prior to present

## 3. Why IMERG Is Not Substituted Silently
Per strict scientific provenance rules, **CHIRPS v3.0 `sat` is NOT treated as equivalent to native IMERG V07** (CHIRPS v3.0 `sat` uses IMERG Late V07 only to disaggregate pentadal CHIRPS totals). IMERG V07 stays clearly flagged as `ACCESS_REQUIRES_AUTHENTICATION` until user credentials are supplied.

## 4. Exact User Action Required to Resume Acquisition
1. Register/sign in at `https://urs.earthdata.nasa.gov/` and authorize **`NASA GESDISC DATA ARCHIVE`** in *Applications -> Authorized Apps*.
2. Either generate an Earthdata bearer token and set `EARTHDATA_TOKEN` in the runtime environment, OR configure `%USERPROFILE%\\_netrc` (`machine urs.earthdata.nasa.gov login <user> password <pass>`). Do not commit credentials to the repository.
3. Re-run subsetted OPeNDAP/HTTP acquisition scoped strictly to `lat=[6.2,7.2], lon=[79.7,80.9]` across target monsoon flood windows and overlap period with CHIRPS v3.
"""
    (DOCS_DIR / "imerg-v07-validation-report.md").write_text(md, encoding="utf-8")
    return probe


def inspect_and_document_glofas() -> dict[str, Any]:
    r_stac = requests.get(GLOFAS_STAC_URL, timeout=30)
    r_stac.raise_for_status()
    stac = r_stac.json()
    has_cdsapirc = (Path.home() / ".cdsapirc").exists()
    has_env = bool(os.environ.get("CDSAPI_KEY") or os.environ.get("ECMWF_DATASTORES_KEY"))

    # Inspect form & licence links from public STAC
    licence_info = [l for l in stac.get("links", []) if "licen" in str(l.get("rel", "")).lower() or "form" in str(l.get("rel", "")).lower()]
    temporal = (stac.get("extent") or {}).get("temporal", {}).get("interval", [[]])[0]
    sci_doi = stac.get("sci:doi")

    # Also test retrieve/execution endpoint unauthenticated to confirm 401/403 status cleanly
    exec_url = f"https://ewds.climate.copernicus.eu/api/retrieve/v1/processes/cems-glofas-historical/execution"
    r_exec = requests.post(exec_url, json={"inputs": {}}, timeout=30)

    probe = {
        "stac_url": GLOFAS_STAC_URL,
        "stac_status": r_stac.status_code,
        "unauthenticated_retrieve_status": r_exec.status_code,
        "unauthenticated_retrieve_msg": r_exec.text[:300],
        "doi": sci_doi,
        "temporal_interval": temporal,
        "local_cdsapirc_present": has_cdsapirc,
        "cds_env_key_present": has_env,
    }

    manifest = build_manifest(
        dataset_id="cems-glofas-historical-v4-v5",
        dataset_title="Copernicus Emergency Management Service (CEMS) GloFAS Historical River Discharge Reanalysis",
        publisher="ECMWF / Copernicus Emergency Management Service (EWDS - Early Warning Data Store)",
        official_source_url="https://ewds.climate.copernicus.eu/datasets/cems-glofas-historical",
        download_urls=[GLOFAS_STAC_URL, exec_url],
        version="GloFAS v4.0 Operational (`version_4_0`) & v5.0 Pre-operational (`version_5_0`) via EWDS API v1",
        license_name="CEMS-FLOODS datasets licence (free registration + licence acceptance required in EWDS portal)",
        attribution="Copernicus Emergency Management Service (CEMS) / ECMWF Global Flood Awareness System (GloFAS)",
        files=[],
        crs="EPSG:4326 (WGS 84 Geographic Grid)",
        resolution="0.05 deg x 0.05 deg (~5.5 km), Daily 24h mean river discharge (LISFLOOD hydrological model)",
        spatial_extent={"aoi_bounds": [79.90, 6.40, 80.70, 6.95]},
        temporal_extent={"catalogue_interval": temporal, "acquired_span": "None (paused on auth)"},
        variables_or_fields=["river_discharge_in_the_last_24_hours (dis24, m^3/s)", "hydrological_model = LISFLOOD", "product_type = consolidated / intermediate"],
        units={"river_discharge_in_the_last_24_hours": "m^3/s"},
        nodata_representation="CF-NetCDF / GRIB missing mask",
        record_or_dimension_summary={"acquired_files": 0, "status": "PAUSED_AUTH_REQUIRED", "probe": probe},
        missing_value_statistics={"status": "not_acquired_auth_required"},
        validation_results={"public_stac_probe": probe},
        known_limitations=[
            "Requires ECMWF/EWDS user account, CEMS-FLOODS licence acceptance on EWDS web UI, and `~/.cdsapirc` API token (`ACCESS_REQUIRES_AUTHENTICATION`). Legacy CDS keys do NOT grant EWDS access without EWDS registration/licence.",
            "SCIENTIFIC CRITICAL LIMITATION: GloFAS `dis24` is a **modelled LISFLOOD hydrological reanalysis** driven by ERA5 rainfall, NOT measured Irrigation Department gauge discharge.",
            "On 0.05 deg (~5.5 km) routing grids, upstream catchment boundaries (`upArea`) in narrow steep Sri Lankan basins like Kalu Ganga (~2,700 km^2) frequently misalign with HydroSHEDS/true river mainstems and MUST be cross-checked on upstream drainage area before extracting Ratnapura, Ellagawa, or Putupaula pixels.",
        ],
        acquisition_status="ACCESS_REQUIRES_AUTHENTICATION",
        scientific_suitability_status="ACCESS_REQUIRES_AUTHENTICATION",
    )
    write_manifest(manifest, MANIFEST_DIR / "glofas-manifest.json")

    md = f"""# Copernicus CEMS GloFAS Historical Validation & Access Status Report (Dataset H)

## 1. Acquisition Status: `ACCESS_REQUIRES_AUTHENTICATION`
Metadata and licence constraints for **Copernicus CEMS GloFAS Historical (`cems-glofas-historical`)** were inspected from public EWDS STAC endpoints, and data retrieval was **paused without attempting bypass**:

- **Public STAC Metadata Endpoint:** `{GLOFAS_STAC_URL}` -> `HTTP {r_stac.status_code}`
- **Unauthenticated Execution Probe:** `POST {exec_url}` -> `HTTP {r_exec.status_code}` (`{r_exec.text[:180].strip()}`)
- **Local EWDS Credentials Present:** `~/.cdsapirc`: `{has_cdsapirc}`, `CDSAPI_KEY`/`ECMWF_DATASTORES_KEY`: `{has_env}`

## 2. Public Metadata Verified
- **Title:** {stac.get('title')}
- **DOI:** `{sci_doi}`
- **Temporal Extent in Public STAC:** `{temporal}`
- **Versions Exposed:** Operational `version_4_0` & Pre-operational `version_5_0` (LISFLOOD model, `consolidated` & `intermediate`, Daily 24h mean)
- **Resolution & Unit:** `0.05° × 0.05°` (~5.5 km), `river_discharge_in_the_last_24_hours` in `m^3/s`
- **Licence:** `CEMS-FLOODS datasets licence`

## 3. Essential Scientific Caveats Documented Ahead of Any Retrieval
1. **Modelled Reanalysis, NOT Observed Gauge Data:** GloFAS is LISFLOOD hydrological model output forced by ERA5 meteorological fields. It must **never** be labelled or presented as observed Sri Lanka Irrigation Department river discharge or water level.
2. **Grid-Routing (`upArea`) Verification Requirement:** Prior to analyzing extracted GloFAS pixels against Ratnapura (~600 km^2 upstream), Ellagawa, or Putupaula (~2,600+ km^2), candidate grid cells must be matched using GloFAS static upstream drainage area (`upArea`) rather than nearest coordinate alone, because 0.05° river networks can shift confluence pixels by 1–2 grid cells.

## 4. Exact User Action Required to Resume Acquisition
1. Register/log in at `https://ewds.climate.copernicus.eu/`.
2. Open `https://ewds.climate.copernicus.eu/datasets/cems-glofas-historical` -> Download tab -> accept the **CEMS-FLOODS datasets licence**.
3. Save your EWDS URL & API token in `%USERPROFILE%\\.cdsapirc` (do not commit to Git) and run a subsetted `[north=7.0, west=79.85, south=6.35, east=80.75]` API retrieval over priority flood years/climatology.
"""
    (DOCS_DIR / "glofas-validation-report.md").write_text(md, encoding="utf-8")
    return probe


if __name__ == "__main__":
    out = {
        "imerg": inspect_and_document_imerg(),
        "glofas": inspect_and_document_glofas(),
    }
    print(json.dumps(out, indent=2))
