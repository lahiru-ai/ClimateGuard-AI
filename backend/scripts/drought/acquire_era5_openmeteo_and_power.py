"""Acquire ERA5/ERA5-Land reanalysis (via Open-Meteo Archive), NASA POWER, NOAA Climate Indices, and Seasonal Forecasts."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    META_DIR,
    RAW_DIR,
    compute_sha256,
    ensure_drought_dirs,
    get_session,
    log_download,
    resumable_download,
    utc_now_iso,
)

OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_SEASONAL_URL = "https://seasonal-api.open-meteo.com/v1/seasonal"
NASA_POWER_MONTHLY_URL = "https://power.larc.nasa.gov/api/temporal/monthly/point"

ERA5_DAILY_VARS = [
    "temperature_2m_mean",
    "temperature_2m_max",
    "temperature_2m_min",
    "dew_point_2m_mean",
    "relative_humidity_2m_mean",
    "wind_speed_10m_mean",
    "shortwave_radiation_sum",
    "precipitation_sum",
    "et0_fao_evapotranspiration",
    "soil_moisture_0_to_7cm_mean",
    "soil_moisture_7_to_28cm_mean",
    "soil_moisture_28_to_100cm_mean",
]


def _load_districts() -> gpd.GeoDataFrame:
    return gpd.read_file(RAW_DIR / "boundaries" / "lka_admin2.geojson").sort_values("adm2_name").reset_index(drop=True)


def fetch_openmeteo_era5_districts() -> dict[str, Any]:
    """Download daily ERA5/ERA5-Land reanalysis (1981-2025) for all 25 Sri Lanka district centroids via batched 3-year requests."""
    out_dir = RAW_DIR / "era5" / "openmeteo_era5_daily"
    out_dir.mkdir(parents=True, exist_ok=True)
    districts = _load_districts()

    # Check if all 25 already exist
    expected_files = [
        out_dir / f"{r['adm2_pcode']}_{r['adm2_name'].replace(' ', '_')}_era5_daily_1981_2025.parquet"
        for _, r in districts.iterrows()
    ]
    if all(p.exists() and p.stat().st_size > 10000 for p in expected_files):
        return {"districts_acquired": 25, "total_bytes": sum(p.stat().st_size for p in expected_files), "dir": str(out_dir)}

    lats = ",".join(str(round(float(x), 4)) for x in districts["center_lat"])
    lons = ",".join(str(round(float(x), 4)) for x in districts["center_lon"])
    chunks = [(f"{y}-01-01", f"{min(y + 2, 2025)}-12-31") for y in range(1981, 2026, 3)]

    sess = get_session()
    per_district_dfs: dict[str, list[pd.DataFrame]] = {r["adm2_pcode"]: [] for _, r in districts.iterrows()}

    for s_date, e_date in chunks:
        params = {
            "latitude": lats,
            "longitude": lons,
            "start_date": s_date,
            "end_date": e_date,
            "daily": ",".join(ERA5_DAILY_VARS),
            "timezone": "Asia/Colombo",
        }
        for attempt in range(6):
            try:
                r = sess.get(OPEN_METEO_ARCHIVE_URL, params=params, timeout=120)
                if r.status_code == 429:
                    wait_s = float(r.headers.get("Retry-After", 65))
                    print(f"  Open-Meteo 429 rate limit on {s_date}..{e_date}, waiting {wait_s:.0f}s...", flush=True)
                    time.sleep(wait_s)
                    continue
                r.raise_for_status()
                payload = r.json()
                if not isinstance(payload, list) or len(payload) != len(districts):
                    raise RuntimeError(f"Unexpected batch payload len={len(payload) if isinstance(payload, list) else type(payload)}")
                for idx, (_, drow) in enumerate(districts.iterrows()):
                    df_c = pd.DataFrame(payload[idx].get("daily", {}))
                    per_district_dfs[drow["adm2_pcode"]].append(df_c)
                print(f"  ERA5 batch {s_date}..{e_date} acquired (25 districts)", flush=True)
                break
            except Exception as exc:
                if attempt == 5:
                    raise RuntimeError(f"Failed ERA5 Open-Meteo batch {s_date}..{e_date}: {exc}")
                time.sleep(5.0 * (attempt + 1))
        time.sleep(3.0)

    acquired = 0
    total_bytes = 0
    for _, row in districts.iterrows():
        pcode = row["adm2_pcode"]
        name = row["adm2_name"]
        lat = float(row["center_lat"])
        lon = float(row["center_lon"])
        dest = out_dir / f"{pcode}_{name.replace(' ', '_')}_era5_daily_1981_2025.parquet"
        df_all = pd.concat(per_district_dfs[pcode], ignore_index=True)
        df_all["adm2_pcode"] = pcode
        df_all["adm2_name"] = name
        df_all["latitude"] = lat
        df_all["longitude"] = lon
        df_all.to_parquet(dest, index=False)
        size = dest.stat().st_size
        sha = compute_sha256(dest)
        log_download("era5_openmeteo_daily", OPEN_METEO_ARCHIVE_URL, str(dest), "ACQUIRED_VALIDATED", size, sha)
        acquired += 1
        total_bytes += size

    return {"districts_acquired": acquired, "total_bytes": total_bytes, "dir": str(out_dir)}


def fetch_nasa_power_monthly() -> dict[str, Any]:
    """Download NASA POWER monthly agroclimatology (1981-2025) for all 25 districts as validation dataset."""
    out_dir = RAW_DIR / "era5" / "nasa_power_monthly"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_parquet = out_dir / "sri_lanka_25_districts_nasa_power_monthly_1981_2025.parquet"
    if out_parquet.exists() and out_parquet.stat().st_size > 10000:
        return {"status": "SKIPPED_EXISTS", "path": str(out_parquet), "bytes": out_parquet.stat().st_size}

    districts = _load_districts()
    sess = get_session()
    params_list = "T2M,T2M_MAX,T2M_MIN,T2MDEW,RH2M,WS2M,ALLSKY_SFC_SW_DWN,PRECTOTCORR,GWETTOP,GWETROOT,GWETPROF"
    records = []

    for _, row in districts.iterrows():
        pcode = row["adm2_pcode"]
        name = row["adm2_name"]
        lat = float(row["center_lat"])
        lon = float(row["center_lon"])
        for attempt in range(4):
            try:
                r = sess.get(
                    NASA_POWER_MONTHLY_URL,
                    params={
                        "parameters": params_list,
                        "community": "AG",
                        "longitude": round(lon, 4),
                        "latitude": round(lat, 4),
                        "start": "1981",
                        "end": "2025",
                        "format": "JSON",
                    },
                    timeout=60,
                )
                r.raise_for_status()
                param_data = r.json()["properties"]["parameter"]
                months = sorted(param_data["T2M"].keys())
                for ym in months:
                    if ym.endswith("13"):  # Annual summary code in NASA POWER
                        continue
                    rec = {
                        "adm2_pcode": pcode,
                        "adm2_name": name,
                        "year_month": f"{ym[:4]}-{ym[4:6]}",
                    }
                    for k, vmap in param_data.items():
                        val = vmap.get(ym, -999.0)
                        rec[f"power_{k.lower()}"] = None if val == -999.0 else float(val)
                    records.append(rec)
                break
            except Exception as exc:
                if attempt == 3:
                    raise RuntimeError(f"NASA POWER failed for {name}: {exc}")
                time.sleep(2.0 * (attempt + 1))
        time.sleep(0.2)

    df = pd.DataFrame(records)
    df.to_parquet(out_parquet, index=False)
    size = out_parquet.stat().st_size
    sha = compute_sha256(out_parquet)
    log_download("nasa_power_monthly", NASA_POWER_MONTHLY_URL, str(out_parquet), "ACQUIRED_VALIDATED", size, sha)
    return {"status": "ACQUIRED_VALIDATED", "path": str(out_parquet), "rows": len(df), "bytes": size}


def fetch_noaa_indices_and_seasonal() -> dict[str, Any]:
    """Download NOAA PSL ENSO/IOD indices and Open-Meteo 7-month seasonal ensemble forecasts."""
    sf_dir = RAW_DIR / "seasonal_forecasts"
    sf_dir.mkdir(parents=True, exist_ok=True)

    # 1. NOAA PSL Nino 3.4, CPC ONI, PSL IOD DMI
    noaa_files = {
        "noaa_nina34_anom.data": "https://psl.noaa.gov/data/correlation/nina34.anom.data",
        "noaa_oni_ascii.txt": "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt",
        "noaa_iod_dmi.data": "https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data",
    }
    noaa_res = {}
    for fname, url in noaa_files.items():
        noaa_res[fname] = resumable_download("noaa_climate_indices", url, sf_dir / fname, timeout=30)

    # 2. Open-Meteo Seasonal Forecast (ECMWF SEAS5 / multi-model up to 7 months ahead)
    om_sf_path = sf_dir / "openmeteo_seasonal_25_districts.json"
    districts = _load_districts()
    sess = get_session()
    if not om_sf_path.exists():
        sf_records = []
        for _, row in districts.iterrows():
            r = sess.get(
                OPEN_METEO_SEASONAL_URL,
                params={
                    "latitude": round(float(row["center_lat"]), 4),
                    "longitude": round(float(row["center_lon"]), 4),
                    "daily": "temperature_2m_mean,precipitation_sum",
                    "timezone": "Asia/Colombo",
                },
                timeout=30,
            )
            r.raise_for_status()
            payload = r.json()
            sf_records.append({
                "adm2_pcode": row["adm2_pcode"],
                "adm2_name": row["adm2_name"],
                "retrieved_at_utc": utc_now_iso(),
                "forecast": payload,
            })
            time.sleep(0.15)
        om_sf_path.write_text(json.dumps(sf_records), encoding="utf-8")
        log_download(
            "openmeteo_seasonal_forecast",
            OPEN_METEO_SEASONAL_URL,
            str(om_sf_path),
            "ACQUIRED_VALIDATED",
            bytes_size=om_sf_path.stat().st_size,
            sha256=compute_sha256(om_sf_path),
        )

    return {"noaa_indices": noaa_res, "openmeteo_seasonal_path": str(om_sf_path)}


def main() -> None:
    ensure_drought_dirs()
    print("[1/3] Downloading NASA POWER monthly (1981-2025) for all 25 districts...", flush=True)
    power_res = fetch_nasa_power_monthly()
    print(f"  NASA POWER: {power_res['status']}", flush=True)

    print("[2/3] Downloading NOAA ENSO/IOD indices & Open-Meteo seasonal forecasts...", flush=True)
    sf_res = fetch_noaa_indices_and_seasonal()
    print("  Seasonal/Indices complete.", flush=True)

    print("[3/3] Downloading ERA5/ERA5-Land daily reanalysis (1981-2025) for all 25 districts...", flush=True)
    era5_res = fetch_openmeteo_era5_districts()
    print(f"  ERA5 complete: {era5_res['districts_acquired']} districts, {era5_res['total_bytes'] / 1e6:.2f} MB", flush=True)

    (META_DIR / "era5_power_seasonal_summary.json").write_text(
        json.dumps({"era5_openmeteo": era5_res, "nasa_power": power_res, "seasonal": sf_res}, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
