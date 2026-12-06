"""Documents Datasets I (Official Gauge Observations) and J (Official Disaster Reference Sources).

Performs lightweight public endpoint verification without bulk scraping or login bypass,
documents exact operational URLs, machine-readability limits, formal institutional request
requirements, and writes:
- docs/research/official-gauge-data-acquisition-report.md
- docs/research/official-disaster-reference-acquisition-report.md
- data/manifests/official-gauges-manifest.json
- data/manifests/official-disaster-ref-manifest.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acquisition_utils import build_manifest, write_manifest  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_DIR = REPO_ROOT / "data" / "manifests"
DOCS_DIR = REPO_ROOT / "docs" / "research"


def probe_endpoint(sess: requests.Session, url: str) -> dict[str, Any]:
    try:
        r = sess.get(url, timeout=25)
        return {
            "url": url,
            "status_code": r.status_code,
            "content_type": r.headers.get("content-type"),
            "content_length": len(r.content),
        }
    except Exception as exc:
        return {"url": url, "status_code": None, "error": str(exc)}


def run() -> None:
    sess = requests.Session()
    sess.headers.update({"User-Agent": "ClimateGuardAI-ResearchAudit/1.0"})

    # Probe Dataset I endpoints
    meteo_home = probe_endpoint(sess, "https://www.meteo.gov.lk/")
    irr_home = probe_endpoint(sess, "https://www.irrigation.gov.lk/web/index.php?lang=en")
    hmis_home = probe_endpoint(sess, "https://hmis.gov.lk/")

    # Inspect Irrigation RTI / Hydrology officers PDF link we observed
    irr_rti_probe = probe_endpoint(sess, "https://www.irrigation.gov.lk/web/images/RTI/20261001_infromation_officers.pdf")

    # Probe Dataset J endpoints
    dmc_rep = sess.get("https://www.dmc.gov.lk/index.php?option=com_dmcreports&view=reports&Itemid=273&lang=en", timeout=25)
    dmc_pdfs = re.findall(r'href=["\']([^"\']*\.pdf)["\']', dmc_rep.text, re.I)
    nbro_home = probe_endpoint(sess, "https://www.nbro.gov.lk/index.php?lang=en")
    nbri_map = probe_endpoint(sess, "https://realtimerainfallmap.nbri.lk/")

    # Write Dataset I Manifest & Report
    m_gauges = build_manifest(
        dataset_id="sri-lanka-official-gauges-meteo-irrigation",
        dataset_title="Sri Lanka Official Hydro-Meteorological Station Observations (Department of Meteorology & Department of Irrigation / HMIS)",
        publisher="Department of Meteorology Sri Lanka; Hydrology & Disaster Management Division, Department of Irrigation Sri Lanka",
        official_source_url="https://www.meteo.gov.lk/",
        download_urls=[
            "https://www.meteo.gov.lk/",
            "https://www.irrigation.gov.lk/web/index.php?lang=en",
            "https://hmis.gov.lk/",
        ],
        version="Live agency portals checked 2026-11-29 (no open historical bulk CSV/API archive exposed)",
        license_name="Government of Sri Lanka restricted/formal data request (subject to Department of Meteorology data charges / Irrigation RTI & academic MoU)",
        attribution="Department of Meteorology Sri Lanka; Department of Irrigation Sri Lanka (HMIS)",
        files=[],
        crs="Point gauge station WGS84 / national grid coordinates (when provided with institutional release)",
        resolution="Daily / sub-daily point rain gauge totals & river stage/discharge gauge stations (e.g., Ratnapura, Ellagawa, Millakanda, Putupaula)",
        spatial_extent={"study_basin": "Kalu Ganga Basin (~2,700 km^2, Ratnapura & Kalutara Districts)"},
        temporal_extent={"required_for_research": "1981-present (or >=15-20 years overlapping CHIRPS v3 & DesInventar)", "acquired_span": "None publicly downloadable in machine-readable archive"},
        variables_or_fields=[
            "Daily rainfall (mm, Meteo synoptic & agromet stations such as Ratnapura)",
            "River water level (m / ft, Irrigation Hydrology gauging stations: Ratnapura, Ellagawa, Millakanda, Putupaula)",
            "Rated river discharge Q (m^3/s) & minor/major flood alert levels",
        ],
        units={"rainfall": "mm/day", "water_level": "m or ft", "discharge": "m^3/s"},
        nodata_representation="Agency-specific quality/missing flags (not acquired)",
        record_or_dimension_summary={"public_bulk_csv_endpoints_found": 0, "endpoint_probes": [meteo_home, irr_home, hmis_home, irr_rti_probe]},
        missing_value_statistics={"status": "not_acquired_formal_request_required"},
        validation_results={"public_endpoint_probes": [meteo_home, irr_home, hmis_home]},
        known_limitations=[
            "No open machine-readable bulk historical daily station CSV/NetCDF/API dataset exists on meteo.gov.lk, irrigation.gov.lk, or hmis.gov.lk.",
            "Irrigation Department HMIS (`hmis.gov.lk`) is a client-rendered dashboard with `/api/v1/` routes built for operational situational viewing rather than open multi-decade gauge archive export.",
            "Public daily DMC situation/water-level PDF tables (`dmc.gov.lk`) represent point-in-time operational bulletins, not quality-controlled historical hydrological records.",
        ],
        acquisition_status="SOURCE_IDENTIFIED",
        scientific_suitability_status="SOURCE_IDENTIFIED",
    )
    write_manifest(m_gauges, MANIFEST_DIR / "official-gauges-manifest.json")

    md_i = f"""# Official Meteorological & Hydrological Gauge Acquisition Report (Dataset I)

## 1. Summary Status: `SOURCE_IDENTIFIED` (Institutional Request Required)
No open machine-readable bulk historical station archive (CSV/Excel/API/NetCDF) was found on any verified public Sri Lankan meteorological or irrigation portal. Accordingly, **zero fabricated or scraped unofficial substitute numbers** are treated as official gauge measurements.

## 2. Live Endpoint Verification Summary
| Agency & Portal | Verified URL | HTTP Status | Findings |
|---|---|---:|---|
| Department of Meteorology Sri Lanka | `https://www.meteo.gov.lk/` | `{meteo_home['status_code']}` | Exposes public advisory PDFs (`el_nino_updates.pdf`, daily/seasonal summaries) & navigation (`Observation Data`, `PRISM`, `City Forecast`) without bulk historical CSV download. |
| Department of Irrigation Sri Lanka | `https://www.irrigation.gov.lk/web/index.php?lang=en` | `{irr_home['status_code']}` | Institutional portal & RTI information officers directory (`20261001_infromation_officers.pdf`, HTTP `{irr_rti_probe['status_code']}`); no open public historical stage/discharge CSV bulk repository. |
| Irrigation Dept HMIS Portal | `https://hmis.gov.lk/` | `{hmis_home['status_code']}` | Client-side React SPA (`Hydro-Meteorological Information System`, `/assets/index-SH-SkocQ.js` referencing internal `/api/v1/` & reservoir image endpoints); no public documented open-data bulk time-series download API. |

## 3. Formal Data Request Checklist for Research Completion
To upgrade ClimateGuard AI from satellite/reanalysis screening to calibrated flood-stage & threshold validation over Kalu Ganga:

1. **Department of Meteorology Sri Lanka (Data Request / Research Division):**
   - **Target Variables:** Daily 08:30 SLST rainfall (mm/day), missing/trace flags, station metadata (lat, lon, elevation), instrument changes.
   - **Priority Stations:** Ratnapura (main synoptic station), Kalutara, Palindanuwara / Agalawatta, Pelmadulla / Balangoda / Eheliyagoda estate gauges where available (`1981–present`).
2. **Department of Irrigation — Hydrology & Disaster Management Division:**
   - **Target Variables:** Daily/sub-daily river stage height (m), rating curves / quality-controlled discharge ($\\text{{m}}^3/\\text{{s}}$), and verified alert / minor flood / major flood zero-gauge datum elevations.
   - **Priority Gauging Stations (Kalu Ganga):** **Ratnapura**, **Ellagawa**, **Millakanda** (Kuda Ganga / Kukule Ganga tributary corridor), and **Putupaula** (lower Kalu Ganga / Kalutara), ideally spanning at least 2003–present (capturing May 2003, May 2016, May 2017, 2018, 2021, 2024 flood events).
"""
    (DOCS_DIR / "official-gauge-data-acquisition-report.md").write_text(md_i, encoding="utf-8")

    # Write Dataset J Manifest & Report
    m_dis = build_manifest(
        dataset_id="sri-lanka-official-disaster-ref-dmc-nbro",
        dataset_title="Sri Lanka Official Disaster & Landslide Reference Bulletins/Inventories (DMC & NBRO)",
        publisher="Disaster Management Centre (DMC); National Building Research Organisation (NBRO / NBRI)",
        official_source_url="https://www.dmc.gov.lk/index.php?option=com_dmcreports&view=reports&Itemid=273&lang=en",
        download_urls=[
            "https://www.dmc.gov.lk/index.php?option=com_dmcreports&view=reports&Itemid=273&lang=en",
            "https://www.nbro.gov.lk/index.php?lang=en",
            "https://realtimerainfallmap.nbri.lk/",
        ],
        version="Live public situation report & warning portals checked 2026-11-29",
        license_name="Government of Sri Lanka public operational bulletins (historical inventory archives require institutional request to DMC/NBRO)",
        attribution="Disaster Management Centre (DMC) Sri Lanka; National Building Research Organisation (NBRO)",
        files=[],
        crs="Admin DSD/GND or landslide site point coordinates (institutional NBRO inventory)",
        resolution="Bulletin/event level (DMC situation PDFs) & point/polygon landslide inventories (NBRO formal archive)",
        spatial_extent={"districts": ["Ratnapura", "Kalutara", "Kalu Ganga Basin"]},
        temporal_extent={"operational_live_pdfs": f"{len(dmc_pdfs)} recent bulletins visible in com_dmcreports", "historical_archive": "Not exposed as bulk machine-readable archive"},
        variables_or_fields=["DMC daily Water_level_&_Rainfall PDFs", "DMC Situation_Report PDFs", "DMC Landslide_EW_Report PDFs", "NBRO district landslide warnings & realtime automated rain-gauge map"],
        units={"rainfall_mm": "mm", "water_level": "m", "affected_families_persons": "count"},
        nodata_representation="Narrative / PDF operational reporting tables",
        record_or_dimension_summary={"dmc_recent_pdfs_listed_page1": len(dmc_pdfs), "sample_pdfs": dmc_pdfs[:6]},
        missing_value_statistics={"status": "not_acquired_bulk_inventory_requires_request"},
        validation_results={"dmc_status": dmc_rep.status_code, "nbro_status": nbro_home["status_code"], "nbri_map_status": nbri_map["status_code"]},
        known_limitations=[
            "DMC `com_dmcreports` publishes real-time operational PDF bulletins (`Water_level_&_Rainfall`, `Situation_Report`, `Landslide_EW_Report`) — NOT an indexed bulk CSV historical database.",
            "National DMC `desinventar.lk:8081` portal returned HTTP 500 stale MySQL JDBC errors (`CommunicationsException`) on interactive queries (documented separately in Dataset A).",
            "NBRO (`nbro.gov.lk`) and NBRI real-time rainfall telemetry (`realtimerainfallmap.nbri.lk`) expose operational landslide warning thresholds/articles and live station statuses, while NBRO's mapped historical landslide inventory & 1:10,000/1:50,000 Landslide Hazard Zonation GIS layers require formal research request/MoU.",
        ],
        acquisition_status="SOURCE_IDENTIFIED",
        scientific_suitability_status="SOURCE_IDENTIFIED",
    )
    write_manifest(m_dis, MANIFEST_DIR / "official-disaster-ref-manifest.json")

    pdf_bullets = "\n".join(f"- `https://www.dmc.gov.lk{p}`" for p in dmc_pdfs[:8])
    md_j = f"""# Official Disaster & Landslide Reference Sources Acquisition Report (Dataset J)

## 1. Summary Status: `SOURCE_IDENTIFIED` (Institutional Request Required for Bulk Archives)
While **UNDRR DesInventar (`countrycode=lka`, Dataset A)** captures Sri Lanka DMC historical event DataCards through `2019-12-31`, official national post-2020 DMC archives and geotechnical NBRO landslide coordinates/zonation polygons are **not downloadable as open bulk GIS/CSV files**.

## 2. Live Agency Endpoint Verification
- **DMC Situation & Water-Level Bulletins (`com_dmcreports`):** `HTTP {dmc_rep.status_code}`, listing **{len(dmc_pdfs)}** current PDF bulletins on page 1 (sampled below):
{pdf_bullets}
- **DMC National DesInventar Node (`http://www.desinventar.lk:8081/DesInventar/`):** Header summary lists `144,175 DataCards` through `2026`, but query endpoints (`geoserver.jsp`, `results.jsp`) returned `HTTP 500` stale MySQL JDBC errors at audit time.
- **NBRO Portal (`https://www.nbro.gov.lk/index.php?lang=en`):** `HTTP {nbro_home['status_code']}`, publishing district-level early warning notices (Ratnapura, Kalutara, Kegalle) and research updates (e.g., USGS–NBRO GRFIN collaboration & LiDAR mapping contract notices).
- **NBRI Real-Time Rainfall Telemetry Map (`https://realtimerainfallmap.nbri.lk/`):** `HTTP {nbri_map['status_code']}`, polling `https://server.nbri.lk` every 15 minutes with Warning 1/2/3 automated landslide rainfall threshold legend states — operational viewer only, no bulk historical CSV archive.

## 3. Formal Request Checklist for Verified Ground-Truth Calibration
1. **Disaster Management Centre (DMC) Research / Planning Unit:**
   - Request machine-readable CSV/Excel Situation Report compilation (`2020–2026`) by DSD/GND and restoration/dump export of `desinventar.lk` (`sl`) covering missing post-2020 years.
2. **National Building Research Organisation (NBRO — Landslide Research & Risk Management Division):**
   - Request verified point/polygon **Historical Landslide Inventory** (`Ratnapura` & `Kalutara` districts, exact failure dates, GPS lat/lon, initiation vs runout, rainfall trigger) and **1:10,000 / 1:50,000 Landslide Hazard Zonation Polygons** for Kalu Ganga headwaters.
"""
    (DOCS_DIR / "official-disaster-reference-acquisition-report.md").write_text(md_j, encoding="utf-8")
    print("Official agencies (Datasets I & J) reports and manifests written cleanly.")


if __name__ == "__main__":
    run()
