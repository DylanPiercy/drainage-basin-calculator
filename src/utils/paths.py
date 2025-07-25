"""
paths.py
~ Paths Module
Utility module for managing all file and directory paths in the project.
"""
from pathlib import Path
from dataclasses import dataclass

# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# External drive directory
EX_DRIVE_DIR = Path("E:/data")

# Optional data directories
_PR_DATA = "puerto_rico_data"
_ST_DATA = "sao_tome_data"
_TEST_DATA = "test_data"

# MODIFY THIS TO CHANGE THE CUSTOM DATASET
_CUSTOM_DATASET = "data"

@dataclass(frozen=True)
class Dataset:
    """
    A class for storing dataset information.
    """
    folder: str
    name: str
    file_count: int
    download_size: float  # MB
    processed_size: float # MB
    estimated_time: float # mins

#TODO: Add download size and processed size and estimated time for each dataset
# STRM3 datasets lookup table
DATASETS_STRM3: dict[str, Dataset] = {
    "1": Dataset(
        folder="sao_tome_data_strm3",
        name="São Tomé and Príncipe",
        file_count=3,
        download_size=0.2,
        processed_size=1.5,
        estimated_time=1.5,
    ),
    "2": Dataset(
        folder="puerto_rico_data_strm3",
        name="Puerto Rico",
        file_count=6,
        download_size=1.5,
        processed_size=1.5,
        estimated_time=1.5,
    ),
    "3": Dataset(
        folder="great_britain_data_strm3",
        name="Great Britain",
        file_count=50,
        download_size=1.5,
        processed_size=1.5,
        estimated_time=1.5,
    ),
    "4": Dataset(
        folder="uk_ireland_data_strm3",
        name="The United Kingdom and Ireland",
        file_count=100,
        download_size=1.5,
        processed_size=1.5,
        estimated_time=1.5,
    ),
    "5": Dataset(
        folder="madagascar_data_strm3",
        name="Madagascar",
        file_count=78,
        download_size=1.5,
        processed_size=1.5,
        estimated_time=1.5,
    ),
    "6": Dataset(
        folder="australia_data_strm3",
        name="Australia",
        file_count=100,
        download_size=1.5,
        processed_size=1.5,
        estimated_time=1.5,
    ),
    "7": Dataset(
        folder="global_data_strm3",
        name="Global",
        file_count=14297,
        download_size=1.5,
        processed_size=1.5,
        estimated_time=5.5,
    ),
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
