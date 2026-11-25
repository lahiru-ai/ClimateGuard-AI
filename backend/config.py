"""
ClimateGuard AI - System Configuration
Centralized configuration parameters, spatial bounding boxes, and monitoring stations
for the Kalu Ganga basin (Ratnapura - Kalutara, Sri Lanka).
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Tuple
import os
from pathlib import Path


# Root directories
BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
GEO_DIR = DATA_DIR / "geo"
REFERENCE_DIR = DATA_DIR / "reference"
RAW_DATA_DIR = BACKEND_DIR / "src" / "data" / "raw"


@dataclass(frozen=True)
class BoundingBox:
    """Geographic Bounding Box in WGS84 coordinates."""
    min_lon: float  # West
    min_lat: float  # South
    max_lon: float  # East
    max_lat: float  # North

    def contains(self, lat: float, lon: float) -> bool:
        """Check if coordinates fall within the bounding box."""
        return (
            self.min_lat <= lat <= self.max_lat and
            self.min_lon <= lon <= self.max_lon
        )


@dataclass(frozen=True)
class StationInfo:
    """Monitoring station / critical location metadata in Kalu Ganga Basin."""
    id: str
    name_en: str
    name_si: str
    name_ta: str
    district: str
    latitude: float
    longitude: float
    elevation_m: float
    is_river_gauge: bool = False
    river_name: str = "Kalu Ganga"
    minor_flood_level_m: float = 0.0
    major_flood_level_m: float = 0.0
    critical_flood_level_m: float = 0.0


# Approximate Rectangular Area of Interest (AOI) for Kalu Ganga Basin (Ratnapura to Kalutara)
# NOTE: This is a rectangular bounding box, NOT a verified hydrological watershed boundary.
KALU_GANGA_BBOX = BoundingBox(
    min_lon=79.90,  # Western extent (Kalutara coast)
    min_lat=6.40,   # Southern extent
    max_lon=80.70,  # Eastern extent (Central Highlands)
    max_lat=6.95    # Northern extent
)

# Reference monitoring locations in Kalu Ganga basin
# NOTE: Coordinates are approximate town/locality reference points (WGS84),
# NOT surveyed Irrigation Department physical gauge GPS coordinates.
KEY_MONITORING_STATIONS: Dict[str, StationInfo] = {
    "KG-RAT": StationInfo(
        id="KG-RAT",
        name_en="Ratnapura Town / Muwagama",
        name_si="රත්නපුර නගරය / මුවගම",
        name_ta="இரத்தினபுரி நகரம் / முவகம",
        district="Ratnapura",
        latitude=6.6828,
        longitude=80.4034,
        elevation_m=34.0,
        is_river_gauge=True,
        river_name="Kalu Ganga",
        minor_flood_level_m=5.20,
        major_flood_level_m=7.50,
        critical_flood_level_m=8.50,
    ),
    "KG-ELL": StationInfo(
        id="KG-ELL",
        name_en="Ellagawa (Kuruwita Confluence)",
        name_si="ඇල්ලගාව (කුරුවිට හන්දිය)",
        name_ta="எல்லகாவ (குருவிட்ட)",
        district="Ratnapura",
        latitude=6.7400,
        longitude=80.2200,
        elevation_m=22.0,
        is_river_gauge=True,
        river_name="Kalu Ganga",
        minor_flood_level_m=10.00,
        major_flood_level_m=10.60,
        critical_flood_level_m=11.50,
    ),
    "KG-PUT": StationInfo(
        id="KG-PUT",
        name_en="Putupaula (Bulathsinhala / Horana)",
        name_si="පුටුපවුල (බුලත්සිංහල / හොරණ)",
        name_ta="புதுபவுல (புளத்சிங்கள / ஹொரண)",
        district="Kalutara",
        latitude=6.6900,
        longitude=80.1000,
        elevation_m=12.0,
        is_river_gauge=True,
        river_name="Kalu Ganga",
        minor_flood_level_m=3.00,
        major_flood_level_m=4.00,
        critical_flood_level_m=5.00,
    ),
    "KG-MIL": StationInfo(
        id="KG-MIL",
        name_en="Millakanda (Kuda Ganga tributary)",
        name_si="මිල්ලකන්ද (කුඩා ගඟ)",
        name_ta="மில்லகந்த (குடா கங்கை)",
        district="Kalutara",
        latitude=6.6000,
        longitude=80.2000,
        elevation_m=18.0,
        is_river_gauge=True,
        river_name="Kuda Ganga (tributary)",
        minor_flood_level_m=5.00,
        major_flood_level_m=6.50,
        critical_flood_level_m=8.00,
    ),
    "KG-MAG": StationInfo(
        id="KG-MAG",
        name_en="Magura (Maguru Ganga tributary)",
        name_si="මගුර (මගුරු ගඟ)",
        name_ta="மகுர (மகுரு கங்கை)",
        district="Kalutara",
        latitude=6.5500,
        longitude=80.2500,
        elevation_m=28.0,
        is_river_gauge=True,
        river_name="Maguru Ganga (tributary)",
        minor_flood_level_m=4.00,
        major_flood_level_m=6.00,
        critical_flood_level_m=7.50,
    ),
    "KG-KAL": StationInfo(
        id="KG-KAL",
        name_en="Kalutara South (Estuary / Coastal Outfall)",
        name_si="දකුණු කළුතර (මෝය කට)",
        name_ta="தெற்கு களுத்துறை (கடற்கரை)",
        district="Kalutara",
        latitude=6.5854,
        longitude=79.9607,
        elevation_m=4.0,
        is_river_gauge=True,
        river_name="Kalu Ganga Estuary",
        minor_flood_level_m=1.20,
        major_flood_level_m=1.80,
        critical_flood_level_m=2.40,
    ),
    "KG-PEL": StationInfo(
        id="KG-PEL",
        name_en="Pelmadulla (Upper Catchment Slopes)",
        name_si="පැල්මඩුල්ල (ඉහළ බෑවුම් කලාපය)",
        name_ta="பெல்மதுல்ல (மேல் சரிவுப் பகுதி)",
        district="Ratnapura",
        latitude=6.6200,
        longitude=80.5400,
        elevation_m=175.0,
        is_river_gauge=False,
    ),
    "KG-KUR": StationInfo(
        id="KG-KUR",
        name_en="Kuruwita (Northern Slopes)",
        name_si="කුරුවිට (උතුරු බෑවුම් කලාපය)",
        name_ta="குருவிட்ட (வட சரிவுப் பகுதி)",
        district="Ratnapura",
        latitude=6.7700,
        longitude=80.3700,
        elevation_m=65.0,
        is_river_gauge=False,
    ),
    "KG-ELA": StationInfo(
        id="KG-ELA",
        name_en="Elapatha (High Landslide Vulnerability Zone)",
        name_si="ඇලපාත (නායයෑම් අධිඅවදානම් කලාපය)",
        name_ta="எலபாத (மண்சரிவு அதிக ஆபத்து வலயம்)",
        district="Ratnapura",
        latitude=6.6300,
        longitude=80.3800,
        elevation_m=55.0,
        is_river_gauge=False,
    ),
}

# Environmental Data APIs & Services
OPEN_METEO_BASE_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_HISTORICAL_URL = "https://archive-api.open-meteo.com/v1/archive"
OPEN_ELEVATION_URL = "https://api.open-elevation.com/api/v1/lookup"

# NBRO (National Building Research Organisation) Reference Rainfall Criteria
# Source: NBRO Landslide Early Warning System (Sri Lanka), https://www.nbro.gov.lk/
# Criteria: >75 mm in 24h (Level 1), >100 mm in 24h (Level 2), >150 mm in 24h OR >75 mm in 1h (Level 3).
# NOTE: ClimateGuard AI evaluates these as informational threshold indicators only
# and NEVER issues independent evacuation orders.
NBRO_THRESHOLDS = {
    "LEVEL_1_YELLOW": {
        "name_en": "Reference Criterion Level 1 (Watch / Yellow)",
        "name_si": "විමර්ශන මට්ටම 1 (අවධානය / කහ)",
        "name_ta": "குறிப்பு நிலை 1 (கவனம் / மஞ்சள்)",
        "rainfall_24h_mm": 75.0,
        "operator": ">",
        "unit": "mm",
        "source": "National Building Research Organisation (NBRO), Sri Lanka",
        "source_url": "https://www.nbro.gov.lk/",
        "action_en": "Informational indicator: more than 75 mm in 24 hours (Level 1 reference). Monitor official NBRO/DMC advisories.",
    },
    "LEVEL_2_AMBER": {
        "name_en": "Reference Criterion Level 2 (Alert / Amber)",
        "name_si": "විමර්ශන මට්ටම 2 (අවවාදය / ඇම්බර්)",
        "name_ta": "குறிப்பு நிலை 2 (எச்சரிக்கை / அம்பர்)",
        "rainfall_24h_mm": 100.0,
        "operator": ">",
        "unit": "mm",
        "source": "National Building Research Organisation (NBRO), Sri Lanka",
        "source_url": "https://www.nbro.gov.lk/",
        "action_en": "Informational indicator: more than 100 mm in 24 hours (Level 2 reference). Follow official NBRO/DMC advisories closely.",
    },
    "LEVEL_3_RED": {
        "name_en": "Reference Criterion Level 3 (Critical Threshold / Red)",
        "name_si": "විමර්ශන මට්ටම 3 (ඉහළ අවදානම් සීමාව / රතු)",
        "name_ta": "குறிப்பு நிலை 3 (உயர் அபாய வரம்பு / சிவப்பு)",
        "rainfall_24h_mm": 150.0,
        "rainfall_1h_mm": 75.0,
        "operator": ">",
        "unit": "mm",
        "source": "National Building Research Organisation (NBRO), Sri Lanka",
        "source_url": "https://www.nbro.gov.lk/",
        "action_en": "Informational indicator: more than 150 mm in 24 hours or more than 75 mm in 1 hour (Level 3 reference). Check official NBRO and DMC directives immediately.",
    },
}

# System Disclaimer Notice
SYSTEM_DISCLAIMER_NOTICE = {
    "en": (
        "NOTICE: ClimateGuard AI provides experimental, computational risk intelligence "
        "and estimates. It does NOT replace official emergency directives, warnings, or "
        "evacuation orders issued by the Disaster Management Centre (DMC), the National "
        "Building Research Organisation (NBRO), or the Department of Meteorology of Sri Lanka."
    ),
    "si": (
        "දැන්වීම: ClimateGuard AI මගින් සපයනු ලබන්නේ පර්යේෂණාත්මක පරිගණක අවදානම් තක්සේරු පමණි. "
        "මෙය ආපදා කළමනාකරණ මධ්‍යස්ථානය (DMC), ජාතික ගොඩනැගිලි පර්යේෂණ සංවිධානය (NBRO) හෝ "
        "කාලගුණ විද්‍යා දෙපාර්තමේන්තුව මගින් නිකුත් කරනු ලබන නිල අනතුරු ඇඟවීම් හෝ උපදෙස් වෙනුවට නොයෙදේ."
    ),
    "ta": (
        "அறிவிப்பு: ClimateGuard AI சோதனை ரீதியான இடர் மதிப்பீடுகளை வழங்குகிறது. "
        "இது அனர்த்த முகாமைத்துவ நிலையம் (DMC), தேசிய கட்டிட ஆராய்ச்சி நிறுவனம் (NBRO) அல்லது "
        "இலங்கை வளிமண்டலவியல் திணைக்களத்தின் உத்தியோகபூர்வ எச்சரிக்கைகளுக்கு மாற்றாக அமையாது."
    ),
}
