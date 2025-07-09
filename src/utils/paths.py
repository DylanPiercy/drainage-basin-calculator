"""
Utility module for managing file paths in the project.
"""
from pathlib import Path


# Defines the project directories
PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = "data"
FILLED_DIR = DATA_DIR / "filled"

OUT_DIR = "outputs"

D8_DIR_DIR = OUT_DIR / "d8_direction"
D8_ACC_DIR = OUT_DIR / "d8_accumulation"

DINF_DIR_DIR = OUT_DIR / "dinf_direction"
DINF_ACC_DIR = OUT_DIR / "dinf_accumulation"

BASINS_DIR = OUT_DIR / "geojson_basins"
MAPS_DIR = OUT_DIR / "maps"


# Defines the suffixes for file types
TIF_SUF = ".tif"
GEOJSON_SUF = ".geojson"

FILLED_SUF = "_filled"

D8_DIR_SUF = "_d8_dir"
D8_ACC_SUF = "_d8_acc"

DINF_DIR_SUF = "_dinf_dir"
DINF_ACC_SUF = "_dinf_acc"

BASIN_SUF = "_basin"
MAP_SUF = "_map"

D8_BASIN_SUF = "_d8" + BASIN_SUF
D8_MAP_SUF = "_d8" + MAP_SUF

DINF_BASIN_SUF = "_dinf" + BASIN_SUF
DINF_MAP_SUF = "_dinf" + MAP_SUF
