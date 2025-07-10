"""
Utility module for managing all file and directory paths in the project.
"""
from pathlib import Path

# Base Directories
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
OUT_DIR = PROJECT_ROOT / "outputs"

# Data Subdirectories
FILLED_DIR = DATA_DIR / "filled"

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
TIF_SUF = ".tif"
GEOJSON_SUF = ".geojson"
HTML_SUF = ".html"

# Filename Fragments
FILLED_SUF = "_filled"
MAP_SUF = "_map"
MASTER_SUF = "_master" + MAP_SUF

D8_DIR_SUF = "_d8_dir"
D8_ACC_SUF = "_d8_acc"
D8_BASIN_SUF = "_d8_basin"

DINF_DIR_SUF = "_dinf_dir"
DINF_ACC_SUF = "_dinf_acc"
DINF_BASIN_SUF = "_dinf_basin"
