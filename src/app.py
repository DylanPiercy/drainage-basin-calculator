import sys
from pathlib import Path
import numpy as np
import rasterio

from d_8 import compute_d8
from d_infinity import compute_d_inf
from delineation import delineate_d8_basin, delineate_dinf_basin
from gui import create_master_map

from data_processing import fill_dems, stitch_tiles

from utils.paths import DATA_DIR, FILLED_DIR, D8_DIR_DIR, D8_ACC_DIR, OUT_DIR, MAPS_DIR


def _initialise_dirs():
    """
    Create the main directories for data, filled DEMs, and outputs.
    """
    print("[INFO]: Initialising directories...")

    DATA_DIR.mkdir(exist_ok=True)
    FILLED_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    D8_DIR_DIR.mkdir(parents=True, exist_ok=True)
    D8_ACC_DIR.mkdir(parents=True, exist_ok=True)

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
    print("\n\n[INFO]: Starting Drainage Basin Calculator...\n")

    # Set program to use D8 and/or D-infinity methods
    to_use_d8 = True
    to_use_dinf = False

    # Initialise directories
    _initialise_dirs()

    # Temporary value to set the region name
    region_name = "Puerto_Rico"

    # Fill depressions in DEMs
    # try:
    #     fill_dems()
    # except KeyboardInterrupt:
    #     print("\n[EXITING]: Process interrupted by user. Exiting...\n")
    #     return

    print("[INFO]: Depression filling completed.")

    # Get all filled tiles
    filled_tiles = _get_filled_tiles()
    raw_tiles = _get_raw_dems()

    # Stitch all filled tiles together
    # try:
    #     stitched_DEM = stitch_tiles(filled_tiles, region_name)
    #     if stitched_DEM is None:
    #         print("[EXITING]: Stitching failed")
    #         return
    # except KeyboardInterrupt:
    #     print("\n[EXITING]: Process interrupted by user. Exiting...\n")
    #     return

    if to_use_d8:
        # Compute D8 flow direction and accumulation on the stitched DEM
        global_dir_file, global_acc_file = compute_d8(filled_tiles[0])

        # Calculate basins
        basins_geojson = delineate_d8_basin(global_dir_file, global_acc_file, region_name)

        # Create the master map for D8
        create_master_map(
            dem_path=filled_tiles[0],
            dir_path=global_dir_file,
            acc_path=global_acc_file,
            basins_path=basins_geojson,
            method="d8"
        )

    print("\n[DONE]: Execution complete")
    print(f"[DONE]: Output maps saved to:\n   - {MAPS_DIR}\n")
    print("[DONE]: Drainage Basin Calculator closing...\n\n")


if __name__ == '__main__':
    main()
