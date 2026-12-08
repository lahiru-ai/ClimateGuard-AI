"""Preprocess Sri Lanka drought datasets, compute SPI/SPEI (1991-2020 baseline), and build leakage-free AI training splits."""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats
from shapely import contains_xy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    META_DIR,
    PROC_DIR,
    RAW_DIR,
    REPO_ROOT,
    TRAIN_DIR,
    ensure_drought_dirs,
    utc_now_iso,
)

DATASET_VERSION = "1.0.0"
REF_START_YEAR = 1991
REF_END_YEAR = 2020


def _build_district_chirps_masks(
    adm2: gpd.GeoDataFrame, origin: np.ndarray, res: np.ndarray, ny: int, nx: int
) -> dict[str, np.ndarray]:
    ox, oy = float(origin[0]), float(origin[1])
    rx, ry = float(res[0]), float(res[1])
    lons = ox + (np.arange(nx) + 0.5) * rx
    lats = oy - (np.arange(ny) + 0.5) * ry
    gx, gy = np.meshgrid(lons, lats)

    masks: dict[str, np.ndarray] = {}
    for _, row in adm2.iterrows():
        m = contains_xy(row.geometry, gx.ravel(), gy.ravel()).reshape((ny, nx))
        if not np.any(m):
            # Fallback to nearest pixel to district centroid (never silently drop a district)
            c = int(np.clip(round((float(row["center_lon"]) - ox) / rx - 0.5), 0, nx - 1))
            r = int(np.clip(round((oy - float(row["center_lat"])) / ry - 0.5), 0, ny - 1))
            m[r, c] = True
        masks[row["adm2_pcode"]] = m
    return masks


def aggregate_chirps_monthly(adm2: gpd.GeoDataFrame) -> pd.DataFrame:
    """Aggregate 1981-2025 CHIRPS v3.0 daily RNL to district monthly rainfall and cross-check monthly COGs."""
    rnl_files = sorted(glob.glob(str(REPO_ROOT / "data" / "raw" / "chirps" / "daily_rnl_lka" / "*.npz")))
    if not rnl_files:
        raise FileNotFoundError("Missing CHIRPS daily RNL files")

    with np.load(rnl_files[0], allow_pickle=False) as sample:
        origin = sample["origin"]
        res = sample["res"]
        nodata = float(sample["nodata"])
        _, ny, nx = sample["data"].shape

    masks = _build_district_chirps_masks(adm2, origin, res, ny, nx)
    pcode_to_name = dict(zip(adm2["adm2_pcode"], adm2["adm2_name"]))

    monthly_grid_list = []
    monthly_ym_list = []
    records = []

    for f in rnl_files:
        yr = int(Path(f).stem.split("_")[4])
        if yr < 1981 or yr > 2025:
            continue
        with np.load(f, allow_pickle=False) as d:
            arr = d["data"].astype(np.float32)
            dates = pd.to_datetime([str(x) for x in d["dates"]])
        valid = (arr != nodata) & (arr >= 0.0)
        arr_clean = np.where(valid, arr, np.nan)

        for month in range(1, 13):
            idx = dates.month == month
            if not np.any(idx):
                continue
            ym = f"{yr:04d}-{month:02d}"
            m_sum = np.nansum(arr_clean[idx], axis=0)
            # If all days in month are NaN for a pixel, keep NaN
            all_nan = np.all(np.isnan(arr_clean[idx]), axis=0)
            m_sum = np.where(all_nan, np.nan, m_sum)
            monthly_grid_list.append(m_sum.astype(np.float32))
            monthly_ym_list.append(ym)

            for pcode, mask in masks.items():
                vals = m_sum[mask]
                valid_vals = vals[~np.isnan(vals)]
                records.append({
                    "adm2_pcode": pcode,
                    "adm2_name": pcode_to_name[pcode],
                    "year_month": ym,
                    "year": yr,
                    "month": month,
                    "chirps_precip_mm": float(np.mean(valid_vals)) if len(valid_vals) > 0 else np.nan,
                    "chirps_valid_pixels": int(len(valid_vals)),
                    "chirps_total_pixels": int(np.sum(mask)),
                })

    # Save 0.05 deg monthly grid
    grid_out = PROC_DIR / "rainfall" / "chirps_monthly_grid_1981_2025.npz"
    np.savez_compressed(
        grid_out,
        data=np.stack(monthly_grid_list, axis=0),
        months=np.array(monthly_ym_list),
        origin=origin,
        res=res,
    )

    df = pd.DataFrame(records).sort_values(["adm2_pcode", "year_month"]).reset_index(drop=True)
    df.to_parquet(PROC_DIR / "rainfall" / "district_monthly_rainfall_1981_2025.parquet", index=False)
    df.to_csv(PROC_DIR / "rainfall" / "district_monthly_rainfall_1981_2025.csv", index=False)
    return df


def aggregate_era5_monthly() -> pd.DataFrame:
    """Aggregate daily Open-Meteo ERA5/ERA5-Land reanalysis (1981-2025) to monthly district variables."""
    files = sorted(glob.glob(str(RAW_DIR / "era5" / "openmeteo_era5_daily" / "*.parquet")))
    if not files:
        raise FileNotFoundError("Missing Open-Meteo ERA5 daily parquet files")

    monthly_dfs = []
    for f in files:
        df = pd.read_parquet(f)
        df["date"] = pd.to_datetime(df["time"])
        df["year_month"] = df["date"].dt.strftime("%Y-%m")
        agg = (
            df.groupby(["adm2_pcode", "adm2_name", "year_month"], as_index=False)
            .agg(
                era5_t2m_mean_c=("temperature_2m_mean", "mean"),
                era5_t2m_max_c=("temperature_2m_max", "max"),
                era5_t2m_min_c=("temperature_2m_min", "min"),
                era5_dewpoint_c=("dew_point_2m_mean", "mean"),
                era5_rh_pct=("relative_humidity_2m_mean", "mean"),
                era5_wind_10m_kmh=("wind_speed_10m_mean", "mean"),
                era5_sw_rad_mj_m2_sum=("shortwave_radiation_sum", "sum"),
                era5_precip_mm=("precipitation_sum", "sum"),
                era5_et0_mm=("et0_fao_evapotranspiration", "sum"),
                era5_sm_0_7cm=("soil_moisture_0_to_7cm_mean", "mean"),
                era5_sm_7_28cm=("soil_moisture_7_to_28cm_mean", "mean"),
                era5_sm_28_100cm=("soil_moisture_28_to_100cm_mean", "mean"),
                era5_valid_days=("temperature_2m_mean", "count"),
            )
        )
        monthly_dfs.append(agg)

    out = pd.concat(monthly_dfs, ignore_index=True).sort_values(["adm2_pcode", "year_month"]).reset_index(drop=True)
    out[["adm2_pcode", "adm2_name", "year_month", "era5_t2m_mean_c", "era5_t2m_max_c", "era5_t2m_min_c", "era5_dewpoint_c", "era5_rh_pct"]].to_parquet(
        PROC_DIR / "temperature" / "district_monthly_temperature_1981_2025.parquet", index=False
    )
    out[["adm2_pcode", "adm2_name", "year_month", "era5_et0_mm", "era5_sw_rad_mj_m2_sum", "era5_wind_10m_kmh"]].to_parquet(
        PROC_DIR / "evapotranspiration" / "district_monthly_et0_1981_2025.parquet", index=False
    )
    out[["adm2_pcode", "adm2_name", "year_month", "era5_sm_0_7cm", "era5_sm_7_28cm", "era5_sm_28_100cm"]].to_parquet(
        PROC_DIR / "soil_moisture" / "district_monthly_soil_moisture_1981_2025.parquet", index=False
    )
    return out


def parse_noaa_psl_table(path: Path, col_name: str, missing_thresh: float = -90.0) -> pd.DataFrame:
    """Parse NOAA PSL 12-month matrix format (year jan feb ... dec)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    rows = []
    for line in lines[1:]:
        parts = line.strip().split()
        if len(parts) != 13:
            continue
        try:
            yr = int(parts[0])
        except ValueError:
            continue
        if yr < 1950 or yr > 2026:
            continue
        for m_idx, val_s in enumerate(parts[1:], start=1):
            val = float(val_s)
            rows.append({
                "year_month": f"{yr:04d}-{m_idx:02d}",
                col_name: np.nan if val <= missing_thresh else val,
            })
    return pd.DataFrame(rows)


def compute_spi(series: pd.Series, months: pd.Series, years: pd.Series, scale: int) -> pd.Series:
    """Compute Standardized Precipitation Index (SPI-k) using Gamma fit on 1991-2020 baseline."""
    roll = series.rolling(window=scale, min_periods=scale).sum()
    spi = pd.Series(np.nan, index=series.index, dtype=float)

    for m in range(1, 13):
        m_mask = months == m
        ref_mask = m_mask & (years >= REF_START_YEAR) & (years <= REF_END_YEAR) & roll.notna()
        ref_vals = roll[ref_mask].values
        if len(ref_vals) < 15:
            continue

        zeros = np.sum(ref_vals <= 0.0)
        q = zeros / len(ref_vals)
        pos_vals = ref_vals[ref_vals > 0.0]
        if len(pos_vals) < 10:
            continue

        # Fit Gamma distribution (floc=0)
        shape, _, scale_param = stats.gamma.fit(pos_vals, floc=0.0)

        target_mask = m_mask & roll.notna()
        vals = roll[target_mask].values
        cdf = np.where(vals <= 0.0, q, q + (1.0 - q) * stats.gamma.cdf(vals, shape, loc=0.0, scale=scale_param))
        cdf = np.clip(cdf, 1e-4, 1.0 - 1e-4)
        spi.loc[target_mask] = np.clip(stats.norm.ppf(cdf), -4.0, 4.0)

    return spi


def compute_spei(water_balance: pd.Series, months: pd.Series, years: pd.Series, scale: int) -> pd.Series:
    """Compute Standardized Precipitation Evapotranspiration Index (SPEI-k) via Log-Logistic (Fisk) on 1991-2020 baseline."""
    roll = water_balance.rolling(window=scale, min_periods=scale).sum()
    spei = pd.Series(np.nan, index=water_balance.index, dtype=float)

    for m in range(1, 13):
        m_mask = months == m
        ref_mask = m_mask & (years >= REF_START_YEAR) & (years <= REF_END_YEAR) & roll.notna()
        ref_vals = roll[ref_mask].values
        if len(ref_vals) < 15:
            continue

        shift = float(np.min(ref_vals)) - 1.0
        shifted_ref = ref_vals - shift
        c, loc, scale_p = stats.fisk.fit(shifted_ref, floc=0.0)

        target_mask = m_mask & roll.notna()
        shifted_tgt = np.maximum(roll[target_mask].values - shift, 1e-3)
        cdf = stats.fisk.cdf(shifted_tgt, c, loc=loc, scale=scale_p)
        cdf = np.clip(cdf, 1e-4, 1.0 - 1e-4)
        spei.loc[target_mask] = np.clip(stats.norm.ppf(cdf), -4.0, 4.0)

    return spei


def add_anomalies_and_indices(df: pd.DataFrame) -> pd.DataFrame:
    """Compute 1991-2020 reference anomalies, SPI-1/3/6/12, and SPEI-3/6/12 per district."""
    df = df.sort_values(["adm2_pcode", "year_month"]).reset_index(drop=True)
    df["water_balance_mm"] = df["chirps_precip_mm"] - df["era5_et0_mm"]

    ref = df[(df["year"] >= REF_START_YEAR) & (df["year"] <= REF_END_YEAR)]
    clim = (
        ref.groupby(["adm2_pcode", "month"], as_index=False)
        .agg(
            clim_precip_mean=("chirps_precip_mm", "mean"),
            clim_precip_std=("chirps_precip_mm", "std"),
            clim_t2m_mean=("era5_t2m_mean_c", "mean"),
            clim_t2m_std=("era5_t2m_mean_c", "std"),
            clim_et0_mean=("era5_et0_mm", "mean"),
            clim_et0_std=("era5_et0_mm", "std"),
            clim_sm_mean=("era5_sm_7_28cm", "mean"),
            clim_sm_std=("era5_sm_7_28cm", "std"),
        )
    )
    df = df.merge(clim, on=["adm2_pcode", "month"], how="left")

    df["precip_anom_mm"] = df["chirps_precip_mm"] - df["clim_precip_mean"]
    df["precip_anom_z"] = df["precip_anom_mm"] / df["clim_precip_std"].replace(0, np.nan)
    df["t2m_anom_c"] = df["era5_t2m_mean_c"] - df["clim_t2m_mean"]
    df["et0_anom_mm"] = df["era5_et0_mm"] - df["clim_et0_mean"]
    df["sm_7_28cm_anom"] = df["era5_sm_7_28cm"] - df["clim_sm_mean"]
    df["sm_7_28cm_anom_z"] = df["sm_7_28cm_anom"] / df["clim_sm_std"].replace(0, np.nan)

    parts = []
    for _, grp in df.groupby("adm2_pcode", sort=False):
        g = grp.copy()
        for k in (1, 3, 6, 12):
            g[f"spi_{k}"] = compute_spi(g["chirps_precip_mm"], g["month"], g["year"], k)
        for k in (3, 6, 12):
            g[f"spei_{k}"] = compute_spei(g["water_balance_mm"], g["month"], g["year"], k)
        parts.append(g)

    out = pd.concat(parts, ignore_index=True)
    out.to_parquet(PROC_DIR / "drought_indices" / "district_drought_indices_1981_2025.parquet", index=False)
    out.to_csv(PROC_DIR / "drought_indices" / "district_drought_indices_1981_2025.csv", index=False)
    return out


def build_training_dataset(df: pd.DataFrame) -> dict[str, Any]:
    """Create leakage-free monthly features, separate 1-12 month targets, and time-based train/val/test splits."""
    static_df = pd.read_parquet(PROC_DIR / "spatial_features" / "district_terrain_landcover.parquet")
    power_df = pd.read_parquet(RAW_DIR / "era5" / "nasa_power_monthly" / "sri_lanka_25_districts_nasa_power_monthly_1981_2025.parquet")
    nino_df = parse_noaa_psl_table(RAW_DIR / "seasonal_forecasts" / "noaa_nina34_anom.data", "nino34_anom")
    dmi_df = parse_noaa_psl_table(RAW_DIR / "seasonal_forecasts" / "noaa_iod_dmi.data", "iod_dmi")

    merged = (
        df.merge(static_df, on=["adm2_pcode", "adm2_name"], how="left")
        .merge(power_df, on=["adm2_pcode", "adm2_name", "year_month"], how="left")
        .merge(nino_df, on="year_month", how="left")
        .merge(dmi_df, on="year_month", how="left")
        .sort_values(["adm2_pcode", "year_month"])
        .reset_index(drop=True)
    )

    # Sri Lanka monsoon seasons + cyclic month encoding
    merged["sin_month"] = np.sin(2 * np.pi * merged["month"] / 12.0)
    merged["cos_month"] = np.cos(2 * np.pi * merged["month"] / 12.0)
    merged["season_code"] = np.select(
        [
            merged["month"].isin([3, 4]),
            merged["month"].isin([5, 6, 7, 8, 9]),
            merged["month"].isin([10, 11]),
        ],
        ["FIM", "SWM_YALA", "SIM"],
        default="NEM_MAHA",
    )

    # Lag features (strictly past observations t-1..t-12)
    lag_cols = ["chirps_precip_mm", "era5_t2m_mean_c", "era5_et0_mm", "era5_sm_7_28cm", "spi_3", "spei_3", "nino34_anom", "iod_dmi"]
    grouped = merged.groupby("adm2_pcode", sort=False)
    for col in lag_cols:
        for lag in (1, 2, 3, 6, 12):
            merged[f"{col}_lag{lag}"] = grouped[col].shift(lag)

    # Missing-data indicators
    core_cols = ["chirps_precip_mm", "era5_t2m_mean_c", "era5_et0_mm", "era5_sm_7_28cm", "spi_1", "spi_3", "spei_3"]
    merged["n_missing_core"] = merged[core_cols].isna().sum(axis=1)
    merged["has_missing_core"] = merged["n_missing_core"] > 0
    merged["dataset_version"] = DATASET_VERSION

    # Save full district aggregates
    merged.to_parquet(PROC_DIR / "district_aggregates" / "sri_lanka_district_monthly_master_1981_2025.parquet", index=False)

    # Separate targets for lead times 1, 3, 6, 12 months ahead (strictly future t+h)
    target_df = merged[["adm2_pcode", "adm2_name", "year_month", "year", "month"]].copy()
    for h in (1, 3, 6, 12):
        target_df[f"target_spi3_h{h}"] = grouped["spi_3"].shift(-h)
        target_df[f"target_spi6_h{h}"] = grouped["spi_6"].shift(-h)
        target_df[f"target_spi12_h{h}"] = grouped["spi_12"].shift(-h)
        target_df[f"target_spei3_h{h}"] = grouped["spei_3"].shift(-h)
        target_df[f"target_sm_anom_z_h{h}"] = grouped["sm_7_28cm_anom_z"].shift(-h)
        target_df[f"target_drought_moderate_h{h}"] = (target_df[f"target_spi3_h{h}"] <= -1.0).astype("float32")
        target_df.loc[target_df[f"target_spi3_h{h}"].isna(), f"target_drought_moderate_h{h}"] = np.nan

    merged.to_parquet(TRAIN_DIR / "features" / "district_monthly_features.parquet", index=False)
    merged.to_csv(TRAIN_DIR / "features" / "district_monthly_features.csv", index=False)
    target_df.to_parquet(TRAIN_DIR / "targets" / "district_drought_targets.parquet", index=False)
    target_df.to_csv(TRAIN_DIR / "targets" / "district_drought_targets.csv", index=False)

    # Time-based splits (1982-2014 train, 2015-2019 val, 2020-2025 test)
    full_tv = merged.merge(target_df.drop(columns=["adm2_name", "year", "month"]), on=["adm2_pcode", "year_month"])
    train_df = full_tv[(full_tv["year"] >= 1982) & (full_tv["year"] <= 2014)]
    val_df = full_tv[(full_tv["year"] >= 2015) & (full_tv["year"] <= 2019)]
    test_df = full_tv[(full_tv["year"] >= 2020) & (full_tv["year"] <= 2025)]

    split_dir = TRAIN_DIR / "train_validation_test"
    train_df.to_parquet(split_dir / "train_1982_2014.parquet", index=False)
    val_df.to_parquet(split_dir / "val_2015_2019.parquet", index=False)
    test_df.to_parquet(split_dir / "test_2020_2025.parquet", index=False)

    return {
        "total_rows": int(len(merged)),
        "districts": int(merged["adm2_pcode"].nunique()),
        "start_month": str(merged["year_month"].min()),
        "end_month": str(merged["year_month"].max()),
        "feature_columns": int(len(merged.columns)),
        "target_columns": int(len(target_df.columns) - 5),
        "splits": {
            "train_1982_2014": int(len(train_df)),
            "val_2015_2019": int(len(val_df)),
            "test_2020_2025": int(len(test_df)),
        },
        "missing_rates_pct": {
            c: round(100.0 * float(merged[c].isna().mean()), 3)
            for c in ["chirps_precip_mm", "era5_t2m_mean_c", "era5_et0_mm", "era5_sm_7_28cm", "spi_3", "spi_12", "spei_3", "nino34_anom", "iod_dmi"]
        },
    }


def main() -> None:
    ensure_drought_dirs()
    adm2 = gpd.read_file(RAW_DIR / "boundaries" / "lka_admin2.geojson").sort_values("adm2_name").reset_index(drop=True)

    print("[1/4] Aggregating CHIRPS v3.0 1981-2025 to district monthly & 0.05 deg grid...")
    chirps_df = aggregate_chirps_monthly(adm2)

    print("[2/4] Aggregating ERA5/ERA5-Land 1981-2025 daily to district monthly...")
    era5_df = aggregate_era5_monthly()

    print("[3/4] Computing 1991-2020 anomalies, SPI-1/3/6/12, and SPEI-3/6/12...")
    base_df = chirps_df.merge(era5_df, on=["adm2_pcode", "adm2_name", "year_month"], how="left")
    idx_df = add_anomalies_and_indices(base_df)

    print("[4/4] Building leakage-free AI training features, targets, and time-based splits...")
    summary = build_training_dataset(idx_df)
    summary["generated_at_utc"] = utc_now_iso()
    summary["dataset_version"] = DATASET_VERSION
    summary["reference_period"] = f"{REF_START_YEAR}-{REF_END_YEAR}"
    (META_DIR / "data_quality_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("  Done! Rows:", summary["total_rows"], "Splits:", summary["splits"])


if __name__ == "__main__":
    main()
