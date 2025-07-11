"""
Top-level application to run D-infinity, delineate basins automatically,
and produce interactive maps without manual threshold input.
"""
import sys
from pathlib import Path

from data_processing import process_single_dem
from d_8 import compute_d8
from d_infinity import compute_d_inf
from delineation import delineate_d8_basin, delineate_dinf_basin
from gui import create_master_map, create_map_acc

from utils.paths import DATA_DIR, FILLED_DIR, OUT_DIR


def _initialise_dirs():
    """
    Create the main directories for data, filled DEMs, and outputs.
    """
    DATA_DIR.mkdir(exist_ok=True)
    FILLED_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)


def _get_dem_files():
    """
    Get all DEM files from the data directory.
    """
    dem_files = list(DATA_DIR.glob("*.tif"))
    
    if not dem_files:
        print(f"No DEM files found in {DATA_DIR}")
        sys.exit(1)

    return sorted(dem_files)


def _process_dem(dem_path, to_use_d8, to_use_dinf):
    """
    Process a single DEM file: fill, compute D8, compute D-infinity,
    delineate basins, and plot results.
    """
    print(f"\nProcessing DEM: {dem_path.name}\n")

    # Fill the DEM
    filled_dem = process_single_dem(dem_path)
    
    # Compute D8 flow direction
    d8_dir_path, d8_acc_path = compute_d8(filled_dem) if to_use_d8 else (None, None)

    # Compute D-infinity flow direction
    dinf_dir_path, dinf_acc_path = compute_d_inf(filled_dem) if to_use_dinf else (None, None)

    # Delineate basins
    dem_name = dem_path.stem
    d8_basins = delineate_d8_basin(d8_dir_path, d8_acc_path, dem_name) if to_use_d8 else None
    dinf_basins = delineate_dinf_basin(dinf_dir_path, dinf_acc_path, dem_name) if to_use_dinf else None

    # Plot the maps for D8
    if to_use_d8:
        try:
            create_master_map(
                dem_path=dem_path,
                dir_path=d8_dir_path,
                acc_path=d8_acc_path,
                basins_path=d8_basins,
                method="d8"
            )
        except ValueError as e:
            print(f"Error: {e}")

    # Plot the maps for D-infinity
    if to_use_dinf:
        try:
            create_master_map(
                dem_path=dem_path,
                dir_path=dinf_dir_path,
                acc_path=dinf_acc_path,
                basins_path=dinf_basins
            )
        except ValueError as e:
            print(f"Error: {e}")
    
    print(f"\nFinished processing {dem_path.name}\n")


def main():
    """
    Main entry point for the application.
    """
    print("Starting the Drainage Basin Calculator...")

    # Set D8 and D-infinity computation methods
    to_use_d8 = True
    to_use_dinf = True

    # Initialise directories
    _initialise_dirs()

    # TODO: change so that it fills all DEMs at once then processes them.

    # Gather all DEM files
    dem_files = _get_dem_files()

    # Process each DEM file
    for dem in dem_files:
        _process_dem(dem, to_use_d8, to_use_dinf)


if __name__ == '__main__':
    """
    Run the application.
    """
    main()
