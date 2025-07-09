"""
Utility module for managing all file and directory paths in the project.
"""
from pathlib import Path

# --- Base Directories ---
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
OUT_DIR = PROJECT_ROOT / "outputs"

# --- Data Subdirectories ---
FILLED_DIR = DATA_DIR / "filled"

# --- Output Subdirectories ---
D8_DIR_DIR = OUT_DIR / "d8_direction"
D8_ACC_DIR = OUT_DIR / "d8_accumulation"
DINF_DIR_DIR = OUT_DIR / "dinf_direction"
DINF_ACC_DIR = OUT_DIR / "dinf_accumulation"
BASINS_DIR = OUT_DIR / "geojson_basins"

# --- Map Output Subdirectories ---
MAPS_DIR = OUT_DIR / "maps"
ELEV_MAPS_DIR = OUT_DIR / "elevation_maps"
DIR_MAPS_DIR = OUT_DIR / "direction_maps"
ACC_MAPS_DIR = OUT_DIR / "accumulation_maps"

# --- File Suffixes ---
TIF_SUF = ".tif"
GEOJSON_SUF = ".geojson"
HTML_SUF = ".html"

# --- Filename Fragments ---
FILLED_SUF = "_filled"
MAP_SUF = "_map"

D8_DIR_SUF = "_d8_dir"
D8_ACC_SUF = "_d8_acc"
D8_BASIN_SUF = "_d8_basin"

DINF_DIR_SUF = "_dinf_dir"
DINF_ACC_SUF = "_dinf_acc"
DINF_BASIN_SUF = "_dinf_basin"










# """
# Utility module for managing file paths in the project.
# """
# from pathlib import Path


# # Defines paths
# PROJECT_ROOT = Path(__file__).resolve().parent.parent

# DATA_DIR = "data"
# FILLED_DIR = DATA_DIR / "filled"

# OUT_DIR = "outputs"

# D8_DIR_DIR = OUT_DIR / "d8_direction"
# D8_ACC_DIR = OUT_DIR / "d8_accumulation"

# DINF_DIR_DIR = OUT_DIR / "dinf_direction"
# DINF_ACC_DIR = OUT_DIR / "dinf_accumulation"

# BASINS_DIR = OUT_DIR / "geojson_basins"
# MAPS_DIR = OUT_DIR / "maps"


# # Defines the suffixes for file types
# TIF_SUF = ".tif"
# GEOJSON_SUF = ".geojson"
# HTML_SUF = ".html"

# FILLED_SUF = "_filled"

# D8_DIR_SUF = "_d8_dir"
# D8_ACC_SUF = "_d8_acc"

# DINF_DIR_SUF = "_dinf_dir"
# DINF_ACC_SUF = "_dinf_acc"

# BASIN_SUF = "_basin"
# MAP_SUF = "_map"

# D8_BASIN_SUF = "_d8" + BASIN_SUF
# D8_MAP_SUF = "_d8" + MAP_SUF

# DINF_BASIN_SUF = "_dinf" + BASIN_SUF
# DINF_MAP_SUF = "_dinf" + MAP_SUF


# # Defines paths and htmls for map creation
# ELEV_MAPS_DIR = OUT_DIR / "elevation_maps"
# D8_ELEV_HTML = ELEV_MAPS_DIR / "d8_ele_map" + HTML_SUF
# DINF_ELEV_HTML = ELEV_MAPS_DIR / "dinf_ele_map" + HTML_SUF

# DIR_MAPS_DIR = OUT_DIR / "direction_maps"
# D8_DIR_HTML = DIR_MAPS_DIR / "d8_dir_map" + HTML_SUF
# DINF_DIR_HTML = DIR_MAPS_DIR / "dinf_dir_map" + HTML_SUF

# ACC_MAPS_DIR = OUT_DIR / "accumulation_maps"
# D8_ACC_HTML = ACC_MAPS_DIR / "d8_acc_map" + HTML_SUF
# DINF_ACC_HTML = ACC_MAPS_DIR / "dinf_acc_map" + HTML_SUF
