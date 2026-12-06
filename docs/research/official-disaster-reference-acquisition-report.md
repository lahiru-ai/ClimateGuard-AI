# Official Disaster & Landslide Reference Sources Acquisition Report (Dataset J)

## 1. Summary Status: `SOURCE_IDENTIFIED` (Institutional Request Required for Bulk Archives)
While **UNDRR DesInventar (`countrycode=lka`, Dataset A)** captures Sri Lanka DMC historical event DataCards through `2019-12-31`, official national post-2020 DMC archives and geotechnical NBRO landslide coordinates/zonation polygons are **not downloadable as open bulk GIS/CSV files**.

## 2. Live Agency Endpoint Verification
- **DMC Situation & Water-Level Bulletins (`com_dmcreports`):** `HTTP 200`, listing **10** current PDF bulletins on page 1 (sampled below):
- `https://www.dmc.gov.lk/images/dmcreports/Water_level_&_Rainfall_2026__1795938243.pdf`
- `https://www.dmc.gov.lk/images/dmcreports/Thunderstorm_advisory_Report_at_1200hrs_on_29__1795936976.pdf`
- `https://www.dmc.gov.lk/images/dmcreports/Situation_Report_on_2026__1795932262.pdf`
- `https://www.dmc.gov.lk/images/dmcreports/Water_level_&_Rainfall_2026__1795926070.pdf`
- `https://www.dmc.gov.lk/images/dmcreports/Water_level_&_Rainfall_2026__1795921576.pdf`
- `https://www.dmc.gov.lk/images/dmcreports/Weather_report_at_0530_hrs_on_2026__1795912531.pdf`
- `https://www.dmc.gov.lk/images/dmcreports/Water_level_&_Rainfall_2026__1795892222.pdf`
- `https://www.dmc.gov.lk/images/dmcreports/Water_level_&_Rainfall_2026__1795871968.pdf`
- **DMC National DesInventar Node (`http://www.desinventar.lk:8081/DesInventar/`):** Header summary lists `144,175 DataCards` through `2026`, but query endpoints (`geoserver.jsp`, `results.jsp`) returned `HTTP 500` stale MySQL JDBC errors at audit time.
- **NBRO Portal (`https://www.nbro.gov.lk/index.php?lang=en`):** `HTTP 200`, publishing district-level early warning notices (Ratnapura, Kalutara, Kegalle) and research updates (e.g., USGS–NBRO GRFIN collaboration & LiDAR mapping contract notices).
- **NBRI Real-Time Rainfall Telemetry Map (`https://realtimerainfallmap.nbri.lk/`):** `HTTP 200`, polling `https://server.nbri.lk` every 15 minutes with Warning 1/2/3 automated landslide rainfall threshold legend states — operational viewer only, no bulk historical CSV archive.

## 3. Formal Request Checklist for Verified Ground-Truth Calibration
1. **Disaster Management Centre (DMC) Research / Planning Unit:**
   - Request machine-readable CSV/Excel Situation Report compilation (`2020–2026`) by DSD/GND and restoration/dump export of `desinventar.lk` (`sl`) covering missing post-2020 years.
2. **National Building Research Organisation (NBRO — Landslide Research & Risk Management Division):**
   - Request verified point/polygon **Historical Landslide Inventory** (`Ratnapura` & `Kalutara` districts, exact failure dates, GPS lat/lon, initiation vs runout, rainfall trigger) and **1:10,000 / 1:50,000 Landslide Hazard Zonation Polygons** for Kalu Ganga headwaters.
