"""
Stage 2 Pilot (DesInventar) + Detailed Metadata Probes for CHIRPS v3 TIFF layout,
SoilGrids WCS layers, GloFAS constraints/form, UN SALB, and Sri Lankan agency portals.
Strictly writes raw pilot CSV only into data/raw/desinventar/pilot/ and probe JSON to scratch/.
"""

import http.cookiejar
import json
from pathlib import Path
import re
import ssl
import struct
import urllib.error
import urllib.parse
import urllib.request

from backend.config import DATA_DIR
from backend.scripts.acquisition_utils import compute_sha256, download_file_safe, is_html_payload_prefix

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    CTX = ssl.create_default_context()


def fetch(url: str, opener=None, data: bytes | None = None, timeout: float = 40.0, max_bytes: int = 400000) -> dict:
    try:
        headers = {"User-Agent": "ClimateGuardAI-Research/1.0"}
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        req = urllib.request.Request(url, data=data, headers=headers)
        cm = opener.open(req, timeout=timeout) if opener else urllib.request.urlopen(req, timeout=timeout, context=CTX)
        with cm as r:
            b = r.read(max_bytes)
            return {
                "url": url,
                "final_url": r.geturl(),
                "status": getattr(r, "status", 200),
                "content_type": r.headers.get("Content-Type"),
                "text": b.decode("utf-8", errors="replace"),
                "raw_len": len(b),
            }
    except urllib.error.HTTPError as e:
        return {"url": url, "status": e.code, "error": str(e)}
    except Exception as e:
        return {"url": url, "status": None, "error": str(e)}


res = {}

# 1. Inspect DesInventar main.jsp form fields & try a stateful session pilot export
cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
main_html = fetch("http://www.desinventar.lk:8081/DesInventar/main.jsp?countrycode=sl&lang=EN", opener=opener, max_bytes=600000)
text_m = main_html.get("text", "")
res["desinventar_main_form"] = {
    "status": main_html.get("status"),
    "cookies": [f"{c.name}={c.value}" for c in cj],
    "forms": re.findall(r'<form[^>]+>', text_m, re.I),
    "select_names": re.findall(r'<select[^>]+name=["\']([^"\']+)', text_m, re.I),
    "input_names": re.findall(r'<input[^>]+name=["\']([^"\']+)["\'][^>]*>', text_m, re.I),
    "event_options": re.findall(r'<option[^>]*value=["\']([^"\']+)["\'][^>]*>\s*(FLOOD|FLASH FLOOD|URBAN FLOOD|LANDSLIDE|CUTTING FAILURE|ROCK FALL|EARTH SLIP)[^<]*', text_m, re.I),
    "ratnapura_opts": [m for m in re.findall(r'<option[^>]*value=["\']([^"\']+)["\'][^>]*>([^<]+)', text_m, re.I) if "ratnapura" in m[1].lower() or "lka009001" in m[0].lower()],
    "kalutara_opts": [m for m in re.findall(r'<option[^>]*value=["\']([^"\']+)["\'][^>]*>([^<]+)', text_m, re.I) if "kalutara" in m[1].lower() or "lka001" in m[0].lower()],
}

# Grab exact main_jsp hidden/action/js submit logic around actiontab / results.jsp / generator.jsp
res["desinventar_main_js"] = re.findall(r'function\s+(?:submit|action|send|doSubmit|view|go)[^\{]*\{[^\}]{0,700}\}', text_m, re.I)[:10]

# Inspect full form inputs in main.jsp
res["desinventar_main_inputs_full"] = re.findall(r'<input[^>]+>', text_m, re.I)[:60]

# 2. Check CHIRPS v3 TIFF header (first 32 KB) via Range request to see IFD / tiling / compression
try:
    req = urllib.request.Request(
        "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/rnl/2025/chirps-v3.0.rnl.2025.01.01.tif",
        headers={"User-Agent": "ClimateGuardAI-Research/1.0", "Range": "bytes=0-32767"},
    )
    with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
        hdr_bytes = r.read()
    # Parse minimal TIFF IFD tags to inspect tiling/strips/compression
    endian = "<" if hdr_bytes[:2] == b"II" else ">"
    magic, ifd_off = struct.unpack(endian + "HI", hdr_bytes[:8])
    tags = {}
    if ifd_off + 2 < len(hdr_bytes):
        n_entries = struct.unpack(endian + "H", hdr_bytes[ifd_off:ifd_off + 2])[0]
        for idx in range(min(n_entries, 40)):
            off = ifd_off + 2 + idx * 12
            if off + 12 > len(hdr_bytes):
                break
            tag, typ, cnt, val_off = struct.unpack(endian + "HHII", hdr_bytes[off:off + 12])
            tags[tag] = {"type": typ, "count": cnt, "val_or_off": val_off}
    res["chirps_tif_header"] = {
        "range_status": r.status,
        "bytes_read": len(hdr_bytes),
        "endian": endian,
        "magic": magic,
        "ifd_offset": ifd_off,
        "width_256": tags.get(256),
        "height_257": tags.get(257),
        "compression_259": tags.get(259),
        "strip_offsets_273": tags.get(273),
        "rows_per_strip_278": tags.get(278),
        "strip_byte_counts_279": tags.get(279),
        "tile_width_322": tags.get(322),
        "tile_length_323": tags.get(323),
        "tile_offsets_324": tags.get(324),
        "tile_byte_counts_325": tags.get(325),
    }
except Exception as exc:
    res["chirps_tif_header"] = {"error": str(exc)}

# 3. SoilGrids WCS 1.0.0 capabilities for remaining target properties
sg_props = {}
for prop in ("clay", "sand", "silt", "soc", "bdod", "phh2o"):
    r_sg = fetch(f"https://maps.isric.org/mapserv?map=/map/{prop}.map&SERVICE=WCS&VERSION=1.0.0&REQUEST=GetCapabilities")
    covs = re.findall(r'<name>([^<]+)</name>', r_sg.get("text", ""))
    sg_props[prop] = {
        "status": r_sg.get("status"),
        "coverage_count": len(covs),
        "sample_coverages": covs[:15],
    }
res["soilgrids_all_props"] = sg_props

# 4. GloFAS constraints & form JSON (already linked in STAC collection)
glofas_form = fetch("https://object-store.os-api.cci2.ecmwf.int:443/cci2-prod-catalogue/resources/cems-glofas-historical/form_d94cdd8be45efe96c120322c149618894686c787e6f26d46e70d6bea844ec753.json")
res["glofas_form_excerpt"] = glofas_form.get("text", "")[:4000]

# 5. GSMB, UN SALB /data, DMC reports, NBRO warnings pages
res["gsmb_maps"] = fetch("https://www.gsmb.gov.lk/index.php?option=com_content&view=article&id=141&Itemid=270&lang=en").get("text", "")[:4000]
res["gsmb_downloads"] = fetch("https://www.gsmb.gov.lk/index.php?option=com_content&view=article&id=153:downloads&catid=46:library-and-information-centre&lang=en&Itemid=101").get("text", "")[:4000]
salb_data = fetch("https://www.un.org/geospatial/en/salb/data")
res["un_salb_data"] = {
    "status": salb_data.get("status"),
    "links": [x for x in re.findall(r'href="([^"]+)"', salb_data.get("text", "")) if any(k in x.lower() for k in ("lka", "sri", "geojson", "shp", "zip", "api", "geoboundaries", "github", "service"))][:30],
}
res["dmc_sitrep_page"] = fetch("https://www.dmc.gov.lk/index.php?option=com_dmcreports&view=reports&Itemid=273&report_type_id=1&lang=en").get("text", "")[:4000]
res["hmis_excerpt"] = fetch("https://hmis.gov.lk/", max_bytes=100000).get("text", "")[:3500]
res["irrigation_excerpt"] = fetch("https://www.irrigation.gov.lk/", max_bytes=120000).get("text", "")[:3500]
res["meteo_excerpt"] = fetch("https://www.meteo.gov.lk/", max_bytes=120000).get("text", "")[:3500]

out_p = Path(r"C:\Users\lahir\.gemini\antigravity\brain\92d1c224-a2a6-46e3-be8c-5eaec11893ac\scratch\probe_details2.json")
out_p.write_text(json.dumps(res, indent=2), encoding="utf-8")
print("Wrote", out_p)
