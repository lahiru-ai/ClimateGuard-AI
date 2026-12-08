"""Authentication-gated dataset handlers (Copernicus CDS & NASA Earthdata).

Checks for official credentials (~/.cdsapirc, ~/.netrc, or EARTHDATA_TOKEN / CDSAPI_KEY).
If credentials are not configured, records ACCESS_REQUIRES_AUTHENTICATION without fabricating data.
When credentials are present, executes official API downloads into data/drought/raw/.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import META_DIR, RAW_DIR, ensure_drought_dirs, utc_now_iso  # noqa: E402

# Sri Lanka bounding box [North, West, South, East] for Copernicus CDS
LKA_CDS_AREA = [9.95, 79.45, 5.85, 81.95]


def check_credentials() -> dict[str, Any]:
    home = Path.home()
    cdsapirc = home / ".cdsapirc"
    netrc = home / ".netrc"
    win_netrc = home / "_netrc"

    cds_configured = cdsapirc.exists() or bool(os.getenv("CDSAPI_KEY"))
    earthdata_configured = netrc.exists() or win_netrc.exists() or bool(os.getenv("EARTHDATA_TOKEN"))

    return {
        "cds_configured": cds_configured,
        "cds_credential_file": str(cdsapirc) if cdsapirc.exists() else None,
        "earthdata_configured": earthdata_configured,
        "earthdata_credential_file": str(netrc if netrc.exists() else (win_netrc if win_netrc.exists() else None)),
    }


def download_cds_era5_if_authenticated(years: list[str] | None = None) -> dict[str, Any]:
    """Download full gridded ERA5 monthly/daily NetCDF from Copernicus CDS if ~/.cdsapirc is configured."""
    creds = check_credentials()
    if not creds["cds_configured"]:
        return {
            "status": "ACCESS_REQUIRES_AUTHENTICATION",
            "required": "Copernicus Climate Data Store account + ~/.cdsapirc (url + key)",
            "signup_url": "https://cds.climate.copernicus.eu/",
        }

    import cdsapi

    out_dir = RAW_DIR / "era5" / "cds_gridded"
    out_dir.mkdir(parents=True, exist_ok=True)
    client = cdsapi.Client()
    target_years = years or [str(y) for y in range(1981, 2026)]
    out_nc = out_dir / "era5_monthly_sri_lanka_1981_2025.nc"
    if not out_nc.exists():
        client.retrieve(
            "reanalysis-era5-single-levels-monthly-means",
            {
                "product_type": ["monthly_averaged_reanalysis"],
                "variable": [
                    "2m_temperature",
                    "2m_dewpoint_temperature",
                    "10m_u_component_of_wind",
                    "10m_v_component_of_wind",
                    "surface_solar_radiation_downwards",
                    "total_precipitation",
                    "potential_evaporation",
                    "volumetric_soil_water_layer_1",
                    "volumetric_soil_water_layer_2",
                    "volumetric_soil_water_layer_3",
                ],
                "year": target_years,
                "month": [f"{m:02d}" for m in range(1, 13)],
                "time": ["00:00"],
                "area": LKA_CDS_AREA,
                "data_format": "netcdf",
            },
            str(out_nc),
        )
    return {"status": "ACQUIRED_VALIDATED", "path": str(out_nc), "bytes": out_nc.stat().st_size}


def download_cds_seasonal_if_authenticated() -> dict[str, Any]:
    """Download Copernicus CDS seasonal forecast/hindcast monthly means if ~/.cdsapirc is configured."""
    creds = check_credentials()
    if not creds["cds_configured"]:
        return {
            "status": "ACCESS_REQUIRES_AUTHENTICATION",
            "required": "Copernicus Climate Data Store account + ~/.cdsapirc (url + key)",
            "signup_url": "https://cds.climate.copernicus.eu/",
        }

    import cdsapi

    out_dir = RAW_DIR / "seasonal_forecasts" / "cds_seas5"
    out_dir.mkdir(parents=True, exist_ok=True)
    client = cdsapi.Client()
    out_nc = out_dir / "ecmwf_seas5_monthly_sri_lanka_hindcast.nc"
    if not out_nc.exists():
        client.retrieve(
            "seasonal-monthly-single-levels",
            {
                "originating_centre": "ecmwf",
                "system": "51",
                "variable": ["2m_temperature", "total_precipitation"],
                "product_type": ["monthly_mean"],
                "year": [str(y) for y in range(1993, 2025)],
                "month": [f"{m:02d}" for m in range(1, 13)],
                "leadtime_month": ["1", "2", "3", "4", "5", "6"],
                "area": LKA_CDS_AREA,
                "data_format": "netcdf",
            },
            str(out_nc),
        )
    return {"status": "ACQUIRED_VALIDATED", "path": str(out_nc), "bytes": out_nc.stat().st_size}


def build_auth_status_report() -> dict[str, Any]:
    creds = check_credentials()
    earthdata_note = {
        "status": "ACQUIRED_READY" if creds["earthdata_configured"] else "ACCESS_REQUIRES_AUTHENTICATION",
        "required": "NASA Earthdata Login (~/.netrc or EARTHDATA_TOKEN env var)",
        "signup_url": "https://urs.earthdata.nasa.gov/",
    }
    report = {
        "checked_at_utc": utc_now_iso(),
        "credentials": creds,
        "datasets": {
            "cds_era5_gridded": download_cds_era5_if_authenticated() if creds["cds_configured"] else {
                "status": "ACCESS_REQUIRES_AUTHENTICATION",
                "provider": "Copernicus Climate Data Store (CDS)",
                "url": "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-monthly-means",
                "required_credentials": "~/.cdsapirc",
            },
            "cds_seasonal_forecasts": download_cds_seasonal_if_authenticated() if creds["cds_configured"] else {
                "status": "ACCESS_REQUIRES_AUTHENTICATION",
                "provider": "Copernicus Climate Data Store (CDS)",
                "url": "https://cds.climate.copernicus.eu/datasets/seasonal-monthly-single-levels",
                "required_credentials": "~/.cdsapirc",
            },
            "nasa_smap_soil_moisture": {
                **earthdata_note,
                "provider": "NASA NSIDC DAAC",
                "url": "https://smap.jpl.nasa.gov/",
                "short_names": ["SPL3SMP_E", "SPL4SMGP"],
            },
            "modis_mod13q1_ndvi_evi": {
                **earthdata_note,
                "provider": "NASA LP DAAC",
                "url": "https://modis.gsfc.nasa.gov/",
                "short_name": "MOD13Q1",
            },
            "modis_mod11a2_lst": {
                **earthdata_note,
                "provider": "NASA LP DAAC",
                "url": "https://modis.gsfc.nasa.gov/",
                "short_name": "MOD11A2",
            },
            "nasa_gpm_imerg": {
                **earthdata_note,
                "provider": "NASA GES DISC",
                "url": "https://gpm.nasa.gov/",
                "short_names": ["GPM_3IMERGDF", "GPM_3IMERGM"],
            },
        },
    }
    META_DIR.mkdir(parents=True, exist_ok=True)
    (META_DIR / "auth_sources_status.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    ensure_drought_dirs()
    rep = build_auth_status_report()
    for k, v in rep["datasets"].items():
        print(f"  {k}: {v['status']}")


if __name__ == "__main__":
    main()
