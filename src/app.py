"""
Top-level application to run D-infinity, delineate basins automatically,
and produce interactive maps without manual threshold input.
"""
import sys
from pathlib import Path

from data_processing import process_single_dem
from d_8 import compute_d8
from d_infinity import compute_d_infinity
from delineation import delineate_basin
from gui import create_master_map

from utils.paths import DATA_DIR, FILLED_DIR, OUT_DIR


def _initialise_dirs():
    """
    Create the main directories for data, filled DEMs, and outputs.
    """
    DATA_DIR.mkdir(exist_ok=True)
    FILLED_DIR.mkdir(exist_ok=True)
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


def _process_dem(dem_path):
    """
    Process a single DEM file: fill, compute D8, compute D-infinity,
    delineate basins, and plot results.
    """
    print(f"\nProcessing DEM: {dem_path.name}\n")

    # Fill the DEM
    filled_dem = process_single_dem(dem_path)
    
    # Compute D8 flow direction
    d8_dir_path, d8_acc_path = compute_d8(filled_dem)

    # Compute D-infinity flow direction
    # dinf_dir_path, dinf_acc_path = compute_d_infinity(filled_dem)

    # Set output GeoJSON path
    d8_out_geojson = OUT_DIR / "basins" / f"{dem_path.stem}_d8_basin.geojson"
    # dinf_out_geojson = OUT_DIR / "basins" / f"{dem_path.stem}_dinf_basin.geojson"

    # Delineate basins
    delineate_basin(d8_dir_path, d8_acc_path, d8_out_geojson)
    # delineate_basin(dinf_dir_path, dinf_acc_path, dinf_out_geojson)

    # Plot the maps for D8
    create_master_map(
        dem_path=dem_path,
        dir_path=d8_dir_path,
        acc_path=d8_acc_path,
        basins_path=d8_out_geojson
    )

    # Plot the maps for D-infinity
    # plot_combined_map(dinf_out_geojson, d_inf_acc_path)
    
    print(f"\nFinished processing {dem_path.name}\n")


def main():
    """
    Main entry point for the application.
    """
    # Initialise directories
    _initialise_dirs()

    # TODO: change so that it fills all DEMs at once then processes them.

    # Gather all DEM files
    dem_files = _get_dem_files()

    # Process each DEM file
    for dem in dem_files:
        _process_dem(dem)


if __name__ == '__main__':
    """
    Run the application.
    """
    main()
