"""
Detailed secondary source & endpoint probe (read-only metadata & DesInventar query form check).
Writes to scratch/probe_details.json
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


def fetch(url: str, timeout: float = 25.0, max_bytes: int = 300000) -> dict:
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
        return {"url": url, "status": e.code, "error": str(e), "headers": dict(e.headers) if e.headers else {}}
    except Exception as e:
        return {"url": url, "status": None, "error": str(e)}


def head(url: str, timeout: float = 25.0) -> dict:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ClimateGuardAI-Research/1.0"}, method="HEAD")
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
            hdrs = {k.lower(): v for k, v in r.headers.items()}
            return {
                "url": url,
                "final_url": r.geturl(),
                "status": getattr(r, "status", 200),
                "content_type": hdrs.get("content-type"),
                "content_length": hdrs.get("content-length"),
                "accept_ranges": hdrs.get("accept-ranges"),
            }
    except urllib.error.HTTPError as e:
        return {"url": url, "status": e.code, "error": str(e)}
    except Exception as e:
        return {"url": url, "status": None, "error": str(e)}


res = {}

# 1. CHIRPS v3 full README + monthly/annual/COG inspect
readme = fetch("https://data.chc.ucsb.edu/products/CHIRPS/v3.0/README-CHIRPSv3.0.txt")
res["chirps_readme"] = readme.get("text", "")
res["chirps_rnl_2025_links"] = re.findall(r'href="([^"]+\.tif)"', fetch("https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/rnl/2025/").get("text", ""))[:5]
res["chirps_monthly_dir"] = re.findall(r'href="([^"]+)"', fetch("https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/").get("text", ""))[:30]
res["chirps_annual_dir"] = re.findall(r'href="([^"]+)"', fetch("https://data.chc.ucsb.edu/products/CHIRPS/v3.0/annual/").get("text", ""))[:30]
res["chirps_daily_dir"] = re.findall(r'href="([^"]+)"', fetch("https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/").get("text", ""))[:30]

# Check COG tiling & vsicurl window read on 1 CHIRPS v3 rnl tif
try:
    import rasterio
    from rasterio.windows import from_bounds
    vsicurl_url = "/vsicurl/https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/rnl/2025/chirps-v3.0.rnl.2025.01.01.tif"
    with rasterio.open(vsicurl_url) as src:
        win = from_bounds(79.90, 6.40, 80.70, 6.95, src.transform)
        arr = src.read(1, window=win)
        res["chirps_vsicurl_test"] = {
            "ok": True,
            "crs": str(src.crs),
            "shape": [src.height, src.width],
            "block_shapes": src.block_shapes,
            "compression": str(src.compression),
            "nodata": src.nodata,
            "win_shape": list(arr.shape),
            "win_min": float(arr.min()),
            "win_max": float(arr.max()),
        }
except Exception as exc:
    res["chirps_vsicurl_test"] = {"ok": False, "error": str(exc)}

# 2. SoilGrids WCS 2.0.0 & 1.0.0 & WebDAV VRT check
res["soilgrids_wcs_200"] = fetch("https://maps.isric.org/mapserv?map=/map/clay.map&SERVICE=WCS&VERSION=2.0.0&REQUEST=GetCapabilities").get("status")
sg_100 = fetch("https://maps.isric.org/mapserv?map=/map/clay.map&SERVICE=WCS&VERSION=1.0.0&REQUEST=GetCapabilities")
res["soilgrids_wcs_100"] = {
    "status": sg_100.get("status"),
    "coverages": re.findall(r'<name>([^<]+)</name>', sg_100.get("text", ""))[:30],
}
res["soilgrids_webdav_clay"] = re.findall(r'href="([^"]+)"', fetch("https://files.isric.org/soilgrids/latest/data/clay/").get("text", ""))[:40]

# 3. IMERG auth redirect check on actual nc4 file
res["imerg_nc4_get"] = fetch("https://gpm1.gesdisc.eosdis.nasa.gov/data/GPM_L3/GPM_3IMERGDF.07/2024/01/3B-DAY.MS.MRG.3IMERG.20240101-S000000-E235959.V07B.nc4", max_bytes=1024)

# 4. GloFAS EWDS catalogue check
res["glofas_ewds"] = fetch("https://ewds.climate.copernicus.eu/api/catalogue/v1/collections/cems-glofas-historical")

# 5. GLiM Dropbox size check
res["glim_dropbox_head"] = head("https://www.dropbox.com/s/9vuowtebp9f1iud/LiMW_GIS%202015.gdb.zip?dl=1")

# 6. UN SALB & official Sri Lanka agency data/map page discovery
salb = fetch("https://www.un.org/geospatial/en/salb")
res["un_salb_links"] = [x for x in re.findall(r'href="([^"]+)"', salb.get("text", "")) if any(k in x.lower() for k in ("lka", "sri", "api", "data", "download"))][:30]
for name, u in [
    ("gsmb", "https://www.gsmb.gov.lk/"),
    ("survey", "https://www.survey.gov.lk/"),
    ("meteo", "https://www.meteo.gov.lk/"),
    ("irrigation", "https://www.irrigation.gov.lk/"),
    ("hmis", "https://hmis.gov.lk/"),
    ("dmc", "https://www.dmc.gov.lk/"),
    ("nbro", "https://www.nbro.gov.lk/"),
]:
    r = fetch(u, max_bytes=120000)
    links = re.findall(r'href="([^"]+)"', r.get("text", ""))
    res[f"agency_{name}"] = {
        "status": r.get("status"),
        "title": re.findall(r'<title[^>]*>(.*?)</title>', r.get("text", ""), re.S | re.I)[:1],
        "interesting_links": [x for x in links if any(k in x.lower() for k in ("data", "map", "report", "bulletin", "gis", "hydro", "rain", "flood", "landslide", "geolog", "download", "csv", "api", "gauge", "level"))][:25],
    }

# 7. DesInventar generator.jsp available variables & script snippet
gen = fetch("http://www.desinventar.lk:8081/DesInventar/generator.jsp?countrycode=sl&lang=EN", max_bytes=300000)
res["desinventar_gen_excerpt"] = re.findall(r'<option[^>]*value=["\']([^"\']*)["\'][^>]*>([^<]*)', gen.get("text", ""))[:80]
res["desinventar_gen_scripts"] = re.findall(r'function\s+\w+\([^)]*\)\s*\{[^}]{0,600}\}', gen.get("text", ""))[:10]

out_path = Path(r"C:\Users\lahir\.gemini\antigravity\brain\92d1c224-a2a6-46e3-be8c-5eaec11893ac\scratch\probe_details.json")
out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
print("Wrote", out_path)
