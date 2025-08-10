"""
paths.py
~ Paths Module
Utility module for managing all file and directory paths in the project.
"""
from pathlib import Path
from dataclasses import dataclass

# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# Custom dataset directory
_CUSTOM_DATASET = "data"

@dataclass(frozen=True)
class Dataset:
    """
    A class for storing dataset information.
    """
    folder: str
    name: str
    file_count: int
    disk_size: float # MB
    estimated_time: float # hours

# STRM3 datasets lookup table
DATASETS_STRM3: dict[str, Dataset] = {
    "1": Dataset(
        folder="sao_tome_data_strm3",
        name="São Tomé and Príncipe",
        file_count=3,
        disk_size=8.25,
        estimated_time=0.2,
    ),
    "2": Dataset(
        folder="puerto_rico_data_strm3",
        name="Puerto Rico",
        file_count=8,
        disk_size=22,
        estimated_time=0.5,
    ),
    "3": Dataset(
        folder="colorado_data_strm3",
        name="Colorado, United States of America (Land-Locked)",
        file_count=28,
        disk_size=77,
        estimated_time=1.75,
    ),
    "4": Dataset(
        folder="madagascar_data_strm3",
        name="Madagascar",
        file_count=76,
        disk_size=209,
        estimated_time=3.1,
    ),
    "5": Dataset(
        folder="uk_ireland_data_strm3",
        name="The United Kingdom and Ireland",
        file_count=90,
        disk_size=247.5,
        estimated_time=3.3,
    ),
    "6": Dataset(
        folder="japan_data_strm3",
        name="Japan",
        file_count=104,
        disk_size=286,
        estimated_time=3.8,
    ),
    "7": Dataset(
        folder="papua_new_guinea_data_strm3",
        name="Papua & Papua New Guinea",
        file_count=119,
        disk_size=327.25,
        estimated_time=4.4,
    ),
    "8": Dataset(
        folder="australia_data_strm3",
        name="Australia",
        file_count=839,
        disk_size=2307.25,
        estimated_time=6.25,
    ),
    "9": Dataset(
        folder="global_data_strm3",
        name="Global",
        file_count=14297,
        disk_size=39316.75,
        estimated_time=540,
    )
}

# Default pointing at “sao tome and principe”
DATA_DIR     = PROJECT_ROOT  / _CUSTOM_DATASET
FILLED_DIR   = DATA_DIR      / "filled"
STITCHED_DIR = DATA_DIR      / "stitched"
TEMP_DIR     = DATA_DIR      / "temp"


# File Suffixes
TXT_SUF     = ".txt"
SH_SUF      = ".sh"
HGT_SUF     = ".hgt"
ZIP_SUF     = ".zip"
_TIF_SUF     = ".tif"
_GEOJSON_SUF = ".geojson"
_HTML_SUF    = ".html"


def set_dataset(key: str):
    """
    Given a key, re-point DATA_DIR (and its dependent subdirs)
    to PROJECT_ROOT / the corresponding strm3 folder.
    """
    try:
        dataset = DATASETS_STRM3[key]
    except KeyError:
        valid = ", ".join(repr(k) for k in DATASETS_STRM3)
        raise ValueError(f"Invalid dataset key {key!r}; choose one of {valid}")
    
    global DATA_DIR, FILLED_DIR, STITCHED_DIR, TEMP_DIR

    DATA_DIR     = PROJECT_ROOT /  dataset.folder
    FILLED_DIR   = DATA_DIR     / "filled"
    STITCHED_DIR = DATA_DIR     / "stitched"
    TEMP_DIR     = DATA_DIR     / "temp"


def check_ds_downloaded(key: str, file_type: str = _TIF_SUF) -> bool:
    """
    Return true if the dataset folder exists and contains the correct number of files
    """
    ds = DATASETS_STRM3.get(key)
    if not ds:
        raise KeyError(f"No such dataset key: {key!r}")

    folder = PROJECT_ROOT / ds.folder

    if not folder.is_dir():
        return False
    if len(list(folder.glob(f"*{file_type}"))) != ds.file_count:
        return False

    return True

# Relative paths for the scripts directory
SCRIPTS_DIR = Path("scripts")
DOWNLOAD_TXTS_DIR = SCRIPTS_DIR / "download_txts"

# Output directory
OUT_DIR = PROJECT_ROOT / "outputs"

# Output Subdirectories
D8_DIR_DIR   = OUT_DIR / "d8_direction"
D8_ACC_DIR   = OUT_DIR / "d8_accumulation"
DINF_DIR_DIR = OUT_DIR / "dinf_direction"
DINF_ACC_DIR = OUT_DIR / "dinf_accumulation"
BASINS_DIR   = OUT_DIR / "geojson_basins"
MAPS_DIR     = OUT_DIR / "maps"

# Filename Fragments
FIL_NOTIF_SUF   = "_filled"
STI_NOTIF_SUF   = "_stitched"
FILLED_SUF      = "_filled" + _TIF_SUF
STITCHED_SUF    = "_stitched" + _TIF_SUF
TEMP_SUF        = "_temp" + _TIF_SUF

_MAP_SUF        = "_map" + _HTML_SUF
D8_MASTER_SUF   = "_d8" + _MAP_SUF
DINF_MASTER_SUF = "_dinf" + _MAP_SUF

D8_DIR_SUF      = "_d8_dir" + _TIF_SUF
D8_ACC_SUF      = "_d8_acc" + _TIF_SUF
D8_BASIN_SUF    = "_d8_basin" + _GEOJSON_SUF

DINF_DIR_SUF    = "_dinf_dir" + _TIF_SUF
DINF_ACC_SUF    = "_dinf_acc" + _TIF_SUF
DINF_BASIN_SUF  = "_dinf_basin" + _GEOJSON_SUF
