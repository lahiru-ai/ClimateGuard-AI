"""
Stage 1 Source Availability, Size & Auth Probe (Read-Only Metadata Inspection).
Writes results to C:\\Users\\lahir\\.gemini\\antigravity\\brain\\92d1c224-a2a6-46e3-be8c-5eaec11893ac\\scratch\\probe_results.json
"""

import json
from pathlib import Path
import re
import ssl
import urllib.error
import urllib.request

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    CTX = ssl.create_default_context()


def fetch_text(url: str, timeout: float = 25.0, max_bytes: int = 200000) -> dict:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ClimateGuardAI-Research/1.0"})
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
            body = r.read(max_bytes)
            hdrs = {k.lower(): v for k, v in r.headers.items()}
            return {
                "url": url,
                "final_url": r.geturl(),
                "status": getattr(r, "status", 200),
                "content_type": hdrs.get("content-type"),
                "content_length": hdrs.get("content-length"),
                "text": body.decode("utf-8", errors="replace"),
            }
    except urllib.error.HTTPError as e:
        return {"url": url, "status": e.code, "error": str(e)}
    except Exception as e:
        return {"url": url, "status": None, "error": str(e)}


def head_url(url: str, timeout: float = 25.0) -> dict:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ClimateGuardAI-Research/1.0"}, method="HEAD")
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
            hdrs = {k.lower(): v for k, v in r.headers.items()}
            return {
                "url": url,
                "status": getattr(r, "status", 200),
                "content_type": hdrs.get("content-type"),
                "content_length": int(hdrs["content-length"]) if hdrs.get("content-length", "").isdigit() else None,
                "accept_ranges": hdrs.get("accept-ranges"),
            }
    except urllib.error.HTTPError as e:
        return {"url": url, "status": e.code, "error": str(e)}
    except Exception as e:
        return {"url": url, "status": None, "error": str(e)}


out = {}

# A. DesInventar generator form inspection
gen = fetch_text("http://www.desinventar.lk:8081/DesInventar/generator.jsp?countrycode=sl&lang=EN")
out["desinventar_generator"] = {
    "status": gen.get("status"),
    "error": gen.get("error"),
    "form_inputs": re.findall(r'<input[^>]+>', gen.get("text", ""), re.I)[:40],
    "selects": re.findall(r'<select[^>]+name=["\']([^"\']+)', gen.get("text", ""), re.I),
    "forms": re.findall(r'<form[^>]+>', gen.get("text", ""), re.I),
}

# B. CHIRPS v3 directory structure & sample COG/TIF check
chirps_root = fetch_text("https://data.chc.ucsb.edu/products/CHIRPS/v3.0/")
chirps_links = re.findall(r'href="([^"]+)"', chirps_root.get("text", ""))
chirps_readme = fetch_text("https://data.chc.ucsb.edu/products/CHIRPS/v3.0/README-CHIRPSv3.0.txt")
chirps_rnl = fetch_text("https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/rnl/")
chirps_sat = fetch_text("https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/sat/")
chirps_sample_tif = head_url("https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/rnl/2025/chirps-v3.0.rnl.2025.01.01.tif")
chirps_sample_sat = head_url("https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/sat/2025/chirps-v3.0.sat.2025.01.01.tif")
out["chirps_v3"] = {
    "root_status": chirps_root.get("status"),
    "root_links": [x for x in chirps_links if not x.startswith("?")][:40],
    "readme_excerpt": chirps_readme.get("text", "")[:2500],
    "rnl_years": re.findall(r'href="(\d{4}/)"', chirps_rnl.get("text", "")),
    "sat_years": re.findall(r'href="(\d{4}/)"', chirps_sat.get("text", "")),
    "sample_rnl_tif": chirps_sample_tif,
    "sample_sat_tif": chirps_sample_sat,
}

# C. IMERG V07 auth probe
out["imerg_v07"] = {
    "gesdisc_dir": head_url("https://gpm1.gesdisc.eosdis.nasa.gov/data/GPM_L3/GPM_3IMERGDF.07/"),
    "opendap_sample": head_url("https://gpm1.gesdisc.eosdis.nasa.gov/opendap/GPM_L3/GPM_3IMERGDF.07/2024/01/3B-DAY.MS.MRG.3IMERG.20240101-S000000-E235959.V07B.nc4"),
}

# D. ESA WorldCover 2021 N06E078 + Grid
out["worldcover_2021"] = {
    "n06e078_head": head_url("https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N06E078_Map.tif"),
    "n06e075_head": head_url("https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N06E075_Map.tif"),
    "n06e081_head": head_url("https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N06E081_Map.tif"),
}

# E. ISRIC SoilGrids WCS & WebDAV
wcs_clay = fetch_text("https://maps.isric.org/mapserv?map=/map/clay.map&SERVICE=WCS&VERSION=2.0.1&REQUEST=GetCapabilities")
out["soilgrids"] = {
    "wcs_clay_status": wcs_clay.get("status"),
    "wcs_clay_error": wcs_clay.get("error"),
    "wcs_clay_coverages": re.findall(r'<wcs:CoverageId>([^<]+)</wcs:CoverageId>', wcs_clay.get("text", ""))[:30],
    "webdav_root": fetch_text("https://files.isric.org/soilgrids/latest/data/")["status"],
}

# F. Geology GSMB & GLiM
gsmb = fetch_text("https://www.gsmb.gov.lk/")
glim = fetch_text("https://www.geo.uni-hamburg.de/en/geologie/forschung/aquatische-geochemie/glim.html")
out["geology"] = {
    "gsmb_status": gsmb.get("status"),
    "gsmb_error": gsmb.get("error"),
    "glim_status": glim.get("status"),
    "glim_links": [x for x in re.findall(r'href="([^"]+)"', glim.get("text", "")) if any(k in x.lower() for k in ("zip", "gdb", "pangaea", "dropbox", "limw", "glim"))][:20],
}

# G. Admin boundaries (HDX CKAN API + UN Geospatial + Survey Dept)
cod_api = fetch_text("https://data.humdata.org/api/3/action/package_show?id=cod-ab-lka")
un_lka = fetch_text("https://www.un.org/geospatial/content/sri-lanka")
un_lka2 = fetch_text("https://www.un.org/geospatial/en/data/lka")
survey_lk = fetch_text("https://www.survey.gov.lk/")
cod_resources = []
if cod_api.get("status") == 200:
    try:
        pkg = json.loads(cod_api["text"]).get("result", {})
        cod_resources = [
            {
                "name": r.get("name"),
                "format": r.get("format"),
                "size": r.get("size"),
                "last_modified": r.get("last_modified"),
                "url": r.get("download_url") or r.get("url"),
            }
            for r in pkg.get("resources", [])
        ]
    except Exception as exc:
        cod_resources = [{"parse_error": str(exc)}]
out["admin_boundaries"] = {
    "cod_api_status": cod_api.get("status"),
    "cod_resources": cod_resources,
    "un_content_srilanka": {"status": un_lka.get("status"), "error": un_lka.get("error"), "links": [x for x in re.findall(r'href="([^"]+)"', un_lka.get("text", "")) if any(k in x.lower() for k in ("shp", "zip", "geojson", "api", "salb", "lka"))][:25]},
    "un_en_data_lka": {"status": un_lka2.get("status"), "error": un_lka2.get("error")},
    "survey_gov_lk": {"status": survey_lk.get("status"), "error": survey_lk.get("error")},
}

# H. Copernicus CDS GloFAS metadata catalogue
cds_meta = fetch_text("https://cds.climate.copernicus.eu/api/catalogue/v1/collections/cems-glofas-historical")
out["glofas_cds"] = {
    "catalogue_status": cds_meta.get("status"),
    "catalogue_error": cds_meta.get("error"),
    "catalogue_excerpt": cds_meta.get("text", "")[:1800],
}

# I & J. Sri Lankan Agencies quick public check
out["official_agencies"] = {
    "meteo": fetch_text("https://www.meteo.gov.lk/", max_bytes=40000).get("status"),
    "irrigation": fetch_text("https://www.irrigation.gov.lk/", max_bytes=40000).get("status"),
    "hmis": fetch_text("https://hmis.gov.lk/", max_bytes=40000).get("status"),
    "dmc": fetch_text("https://www.dmc.gov.lk/", max_bytes=40000).get("status"),
    "nbro": fetch_text("https://www.nbro.gov.lk/", max_bytes=40000).get("status"),
}

dest = Path(r"C:\Users\lahir\.gemini\antigravity\brain\92d1c224-a2a6-46e3-be8c-5eaec11893ac\scratch\probe_results.json")
dest.write_text(json.dumps(out, indent=2), encoding="utf-8")
print("Wrote", dest)
