"""Paths and constants shared by the notebook, the library code and the scripts."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
VIDEO_DIR = OUTPUT_DIR / "videos"
IMAGE_DIR = OUTPUT_DIR / "images"
CHECK_DIR = OUTPUT_DIR / "checks"

# NASA FIRMS download (VIIRS NOAA-21): the zip is tracked, the extracted json files are not
ZIP_PATH = DATA_DIR / "DL_FIRE_J2V-C2_826101.zip"
ARCHIVE_JSON = DATA_DIR / "fire_archive_J2V-C2_826101.json"
NRT_JSON = DATA_DIR / "fire_nrt_J2V-C2_826101.json"

# Natural Earth boundaries, downloaded once and cached in data/naturalearth/
NE_COUNTRIES_URL = "https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries.zip"
NE_LAND_URL = "https://naciscdn.org/naturalearth/10m/physical/ne_10m_land.zip"
NE_CACHE_DIR = DATA_DIR / "naturalearth"

# Map window (Indonesia)
LON_MIN, LON_MAX = 94, 142
LAT_MIN, LAT_MAX = -11.5, 9.5
EXTENT = (LON_MIN, LON_MAX, LAT_MIN, LAT_MAX)

BG = "#1a1a1a"
