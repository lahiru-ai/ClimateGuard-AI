# NASA GPM IMERG V07 Validation & Access Status Report (Dataset C)

## 1. Acquisition Status: `ACCESS_REQUIRES_AUTHENTICATION`
Download of **NASA GPM IMERG Final Precipitation L3 Daily V07 (`GPM_3IMERGDF.07`)** was **paused without attempting bypass** upon verifying authentication gating on official GES DISC endpoints:

- **HTTP Bulk Data Endpoint Tested:** `https://gpm1.gesdisc.eosdis.nasa.gov/data/GPM_L3/GPM_3IMERGDF.07/2024/01/3B-DAY.MS.MRG.3IMERG.20240101-S000000-E235959.V07B.nc4`
- **Observed HTTP Response:** `HTTP 302` (`www-authenticate: None`, redirect target: `https://urs.earthdata.nasa.gov/oauth/authorize/?scope=uid&app_type=401&client_id=e2WVk8Pw6weeLUKZYOxvTQ&response_type=code&redirect_uri=https%3A%2F%2Fgpm1.gesdisc.eosdis.nasa.gov%2Fdata-redirect&state=aHR0cHM6Ly9ncG0xLmdlc2Rpc2MuZW9zZGlzLm5hc2EuZ292L2RhdGEvR1BNX0wzL0dQTV8zSU1FUkdERi4wNy8yMDI0LzAxLzNCLURBWS5NUy5NUkcuM0lNRVJHLjIwMjQwMTAxLVMwMDAwMDAtRTIzNTk1OS5WMDdCLm5jNA`)
- **OPeNDAP Info Endpoint Tested:** `https://gpm1.gesdisc.eosdis.nasa.gov/opendap/GPM_L3/GPM_3IMERGDF.07/2024/01/3B-DAY.MS.MRG.3IMERG.20240101-S000000-E235959.V07B.nc4.info` -> `HTTP 200`
- **Local Credential State Checked:** `_netrc`/`.netrc` present: `False`; `EARTHDATA_TOKEN` env var present: `False`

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
2. Either generate an Earthdata bearer token and set `EARTHDATA_TOKEN` in the runtime environment, OR configure `%USERPROFILE%\_netrc` (`machine urs.earthdata.nasa.gov login <user> password <pass>`). Do not commit credentials to the repository.
3. Re-run subsetted OPeNDAP/HTTP acquisition scoped strictly to `lat=[6.2,7.2], lon=[79.7,80.9]` across target monsoon flood windows and overlap period with CHIRPS v3.
