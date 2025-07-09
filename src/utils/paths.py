"""
Utility module for managing file paths in the project.
"""
from pathlib import Path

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

