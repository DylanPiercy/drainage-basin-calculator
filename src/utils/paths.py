"""
paths.py
~ Paths Module
Utility module for managing all file and directory paths in the project.
"""
from pathlib import Path

# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# External drive directory
EX_DRIVE_DIR = Path("E:/data")

# Optional data directories
_PR_DATA = "puerto_rico_data"
_ST_DATA = "sao_tome_data"
_PR3_DATA = "puerto_rico_data_strm3"
_ST3_DATA = "sao_tome_data_strm3"
_TEST_DATA = "test_data"
_MAD3_DATA = "madagascar_data_strm3"

# Data directory
DATA_DIR = PROJECT_ROOT / _TEST_DATA

# Data Subdirectories
FILLED_DIR = DATA_DIR / "filled"
TEMP_DIR = DATA_DIR / "temp"
STITCHED_DIR = DATA_DIR / "stitched"

# Output directory
OUT_DIR = PROJECT_ROOT / "outputs"

# Output Subdirectories
D8_DIR_DIR = OUT_DIR / "d8_direction"
D8_ACC_DIR = OUT_DIR / "d8_accumulation"
DINF_DIR_DIR = OUT_DIR / "dinf_direction"
DINF_ACC_DIR = OUT_DIR / "dinf_accumulation"
BASINS_DIR = OUT_DIR / "geojson_basins"
MAPS_DIR = OUT_DIR / "maps"

# File Suffixes
_TIF_SUF = ".tif"
_GEOJSON_SUF = ".geojson"
_HTML_SUF = ".html"

# Filename Fragments
FILLED_SUF = "_filled" + _TIF_SUF
STITCHED_SUF = "_stitched" + _TIF_SUF
TEMP_SUF = "_temp" + _TIF_SUF

_MAP_SUF = "_map" + _HTML_SUF
D8_MASTER_SUF = "_d8" + _MAP_SUF
DINF_MASTER_SUF = "_dinf" + _MAP_SUF

D8_DIR_SUF = "_d8_dir" + _TIF_SUF
D8_ACC_SUF = "_d8_acc" + _TIF_SUF
D8_BASIN_SUF = "_d8_basin" + _GEOJSON_SUF

DINF_DIR_SUF = "_dinf_dir" + _TIF_SUF
DINF_ACC_SUF = "_dinf_acc" + _TIF_SUF
DINF_BASIN_SUF = "_dinf_basin" + _GEOJSON_SUF
