# Sri Lanka Geological Information & GLiM Assessment Report (Dataset F)

## 1. Official Sri Lankan Source Check (`gsmb.gov.lk`)
- **Authority:** Geological Survey and Mines Bureau (GSMB), Cartography Unit (`https://www.gsmb.gov.lk/index.php?option=com_content&view=article&id=141&Itemid=195&lang=en`).
- **Verification Result:** Public pages return `HTTP 200` describing **21 published sheets** of *Sri Lanka 1:100,000 Geology (Provisional Series)* (BGS 1994 & AusAID 1999+), plus a 1:250,000 composite map. **Zero open public Shapefile/GeoJSON/GeoPackage GIS downloads** exist on `gsmb.gov.lk`.
- **Excerpt Verified:** `ts Home Information Maps Maps Geological Mapping A major function of the Geological Survey and Mines Bureau (GSMB), as mandated by its Act, is to prepare and publish different types of geological maps of the country. Its Cartography Unit is one of the main supporting branches. Twenty-one (21) maps, titled ‘SRI LANKA 1:100,000 Geology (Provisional Series)’ cover the entire land area of the country. Of these, one (1) composite map at 1:250 000 scale featuring seven (7) 1:100,000 scale maps were published under the sponsorship of the British Geological Survey (BGS) in 1994 and another fourteen (14) maps published under Australian finance and tec...`
- **Action Required for Official 1:100,000 Vector Geology:** Formal purchase/research data request to GSMB Cartography Unit / Director General (`569 Epitamulla Road, Pitakotte`) specifying 1:100,000 Quadrangle Sheets covering Kalu Ganga (Ratnapura, Panadura–Horana, Rakwana/Alutgama quadrangles) plus structural lineaments & regolith thickness where mapped.

## 2. Secondary Global Dataset Assessment (GLiM v1.0)
- **Evaluated Archive 1 (`LiMW_GIS 2015.gdb.zip`, 1:3,750,000 global FileGDB):** Reachable (`HTTP 200`, `0` bytes = `1.06 GiB`). **Not downloaded** per size/suitability discipline because: (a) global 1:3.75M generalized polygons cannot resolve Kalu Ganga Highland Complex charnockite/marble/quartzite bands or alluvial valley fills; (b) FileGDB C-extension drivers (`pyogrio`/GDAL) are currently blocked by OS App Control.
- **Evaluated Archive 2 (`PANGAEA.788537` GLiM v1.0 0.5° Gridded ASCII, `36.6 KB`):** Downloaded into [`data/raw/geology/`](file:///d:/ClimateGuard%20AI/data/raw/geology/PANGAEA_788537_glim_wgs84_0point5deg.zip) strictly as an empirical demonstration of global grid resolution limits over `[79.5–81.0°E, 6.0–7.5°N]`:

| Cell Center (Lon, Lat) | GLiM Code | Lithology Class |
|---|---|---|
| (79.75, 7.25) | `None` | NoData |
| (80.25, 7.25) | `8` | code_8 |
| (80.75, 7.25) | `8` | code_8 |
| (79.75, 6.75) | `None` | NoData |
| (80.25, 6.75) | `8` | code_8 |
| (80.75, 6.75) | `8` | code_8 |
| (79.75, 6.25) | `None` | NoData |
| (80.25, 6.25) | `8` | code_8 |
| (80.75, 6.25) | `8` | code_8 |

## 3. Scientific Suitability Determination
- **Acquisition Status:** `ACQUIRED_WITH_LIMITATIONS` (GLiM 0.5° reference acquired; GSMB 1:100,000 formal request required).
- **Scientific Suitability Status:** **`NOT_SCIENTIFICALLY_SUITABLE`** for local landslide geology inputs — ClimateGuard AI **must NOT** feed coarse GLiM global classes into landslide hazard modeling as a substitute for GSMB 1:100,000 lithology/structural mapping or NBRO hazard zones.
