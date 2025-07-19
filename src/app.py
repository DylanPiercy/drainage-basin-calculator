import sys
from pathlib import Path
import numpy as np

from d_8 import compute_d8
from d_infinity import compute_d_inf
from delineation import delineate_d8_basin, delineate_dinf_basin
from gui import create_master_map

# from src.data_processing.depression_filler import fill_dems
from data_processing import stitch_tiles
from d_8.d_8 import compute_d8
from d_8.flow_acc_d8 import calc_flow_accumulation

from utils.paths import DATA_DIR, FILLED_DIR, D8_DIR_DIR, D8_ACC_DIR, OUT_DIR
from utils.constants import nbr_offsets
from utils.d_utils import setup_output_dirs, read_dem, write_tiff
import rasterio
from rasterio.merge import merge


def _initialise_dirs():
    """
    Create the main directories for data, filled DEMs, and outputs.
    """
    print("[INFO]: Initialising directories...")

    DATA_DIR.mkdir(exist_ok=True)
    FILLED_DIR.mkdir(parents=True, exist_ok=True)
    D8_DIR_DIR.mkdir(parents=True, exist_ok=True)
    D8_ACC_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[INFO]: Directories initialised.\n")


def _get_raw_dems():
    """
    Get all source DEMs from DATA_DIR.
    """
    dem_files = list(DATA_DIR.glob("*.tif"))
    if not dem_files:
        print(f"No DEM files found in {DATA_DIR}")
        sys.exit(1)
    return sorted(dem_files)


def _get_filled_tiles():
    """
    Get all filled DEM tiles from FILLED_DIR.
    """
    filled = list(FILLED_DIR.glob("*.tif"))
    if not filled:
        print(f"No filled DEM tiles found in {FILLED_DIR}")
        sys.exit(1)
    return sorted(filled)


def main():
    print("[INFO]: Starting Drainage Basin Calculator...")

    # Set program to use D8 and/or D-infinity methods
    to_use_d8 = True
    to_use_dinf = False

    # Initialise directories
    _initialise_dirs()

    # Get all tiles
    raw_tiles = _get_raw_dems()
    filled_tiles = _get_filled_tiles()

    # Temporary value to set the region name
    raw_region_name = "Puerto_Rico_RAW"
    region_name = "Puerto_Rico"

    # Stitch all filled tiles together
    # stitched_raw_DEM = stitch_tiles(raw_tiles, raw_region_name)
    # stitched_DEM = stitch_tiles(filled_tiles, region_name)
    stitched_DEM = filled_tiles[0]

    if to_use_d8:
        # Compute D8 flow direction and accumulation on the stitched DEM
        global_dir_file, global_acc_file = compute_d8(stitched_DEM)

        # Calculate basins
        basins_geojson = delineate_d8_basin(global_dir_file, global_acc_file, region_name)
        # basins_geojson = None

        # Create the master map for D8
        create_master_map(
            dem_path=stitched_DEM,
            dir_path=global_dir_file,
            acc_path=global_acc_file,
            basins_path=basins_geojson,
            method="d8"
        )

    print("Finished all computations and mosaics.")


if __name__ == '__main__':
    main()
