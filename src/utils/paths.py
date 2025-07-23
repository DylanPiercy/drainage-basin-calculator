"""
Utility module for managing all file and directory paths in the project.
"""
from pathlib import Path

# Base Directories
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

_PR_DATA = "puerto_rico_data"
_ST_DATA = "sao_tome_data"
_PR3_DATA = "puerto_rico_data_strm3"
_ST3_DATA = "sao_tome_data_strm3"
_TEST_DATA = "test_data"
_MAD3_DATA = "madagascar_data_strm3"

DATA_DIR = PROJECT_ROOT / _TEST_DATA
OUT_DIR = PROJECT_ROOT / "outputs"

# External Drive Directory
EX_DRIVE_DIR = Path("E:/data")

# Data Subdirectories
FILLED_DIR = DATA_DIR / "filled"
TEMP_DIR = DATA_DIR / "temp"
STITCHED_DIR = DATA_DIR / "stitched"

# Output Subdirectories
D8_DIR_DIR = OUT_DIR / "d8_direction"
D8_ACC_DIR = OUT_DIR / "d8_accumulation"
DINF_DIR_DIR = OUT_DIR / "dinf_direction"
DINF_ACC_DIR = OUT_DIR / "dinf_accumulation"
BASINS_DIR = OUT_DIR / "geojson_basins"

# Map Output Subdirectories
MAPS_DIR = OUT_DIR / "maps"
ELEV_MAPS_DIR = OUT_DIR / "elevation_maps"
DIR_MAPS_DIR = OUT_DIR / "direction_maps"
ACC_MAPS_DIR = OUT_DIR / "accumulation_maps"

# File Suffixes
_TIF_SUF = ".tif"
_GEOJSON_SUF = ".geojson"
_HTML_SUF = ".html"

# Filename Fragments
FILLED_SUF = "_filled" + _TIF_SUF
STITCHED_SUF = "_stitched" + _TIF_SUF
TEMP_SUF = "_temp" + _TIF_SUF
MAP_SUF = "_map" + _HTML_SUF
_MASTER_SUF = "_master" + MAP_SUF
D8_MASTER_SUF = "_d8" + _MASTER_SUF
DINF_MASTER_SUF = "_dinf" + _MASTER_SUF

D8_DIR_SUF = "_d8_dir" + _TIF_SUF
D8_ACC_SUF = "_d8_acc" + _TIF_SUF
D8_BASIN_SUF = "_d8_basin" + _GEOJSON_SUF

DINF_DIR_SUF = "_dinf_dir" + _TIF_SUF
DINF_ACC_SUF = "_dinf_acc" + _TIF_SUF
DINF_BASIN_SUF = "_dinf_basin" + _GEOJSON_SUF
