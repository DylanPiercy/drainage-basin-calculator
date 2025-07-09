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
from gui import create_dir_map, create_acc_map, plot_geojson, plot_combined_map


def _initialise_dirs():
    """
    Create necessary directories for output files.
    """
    project_dir  = Path(__file__).resolve().parent.parent

    data_dir = project_dir / "data"

    filled_dir = data_dir / "filled"
    filled_dir.mkdir(exist_ok=True)

    out_dir = project_dir / "outputs"
    out_dir.mkdir(exist_ok=True)

    return data_dir, filled_dir, out_dir


def _get_dem_files(data_dir):
    """
    Get all DEM files from the data directory.
    """
    dem_files = list(data_dir.glob("*.tif"))
    
    if not dem_files:
        print(f"No DEM files found in {data_dir}")
        sys.exit(1)

    return sorted(dem_files)


def _process_dem(dem_path, filled_dir, out_dir):
    """
    Process a single DEM file: fill, compute D8, compute D-infinity,
    delineate basins, and plot results.
    """
    print(f"\nProcessing DEM: {dem_path.name}\n")

    # Fill the DEM
    filled_dem = process_single_dem(dem_path, filled_dir)
    
    # Compute D8 flow direction
    d8_dir_path, d8_acc_path = compute_d8(filled_dem, out_dir)

    # Create D8 flow direction and accumulation maps
    print("\nCreating D8 flow direction and accumulation maps...")
    create_dir_map(d8_dir_path)
    create_acc_map(d8_acc_path)

    # Compute D-infinity flow direction
    # d_inf_dir_path, d_inf_acc_path = compute_d_infinity(filled_dem, out_dir)

    # Create D-infinity flow direction and accumulation maps
    # print("\nCreating D-infinity flow direction and accumulation maps...")
    # create_dir_map(d_inf_dir_path)
    # create_acc_map(d_inf_acc_path)

    # Set output GeoJSON path
    d8_out_geojson = out_dir / "basins" / f"{dem_path.stem}_d8_basin.geojson"
    dinf_out_geojson = out_dir / "basins" / f"{dem_path.stem}_dinf_basin.geojson"

    # Delineate basins
    delineate_basin(d8_dir_path, d8_acc_path, d8_out_geojson)
    # delineate_basin(d_inf_dir_path, d_inf_acc_path, dinf_out_geojson)

    # Plot the basins
    plot_geojson(d8_out_geojson)
    # plot_geojson(dinf_out_geojson)

    # Plot combined map with basin and flow accumulation
    print("\nPlotting combined map with basins and flow accumulation...")
    plot_combined_map(d8_out_geojson, d8_acc_path)
    # plot_combined_map(dinf_out_geojson, d_inf_acc_path)
    
    print(f"\nFinished processing {dem_path.name}\n")


def main():
    """
    Main entry point for the application.
    """
    # Initialise directories
    data_dir, filled_dir, out_dir = _initialise_dirs()

    # Gather all DEM files
    dem_files = _get_dem_files(data_dir)

    # Process each DEM file
    for dem in dem_files:
        _process_dem(dem, filled_dir, out_dir)


if __name__ == '__main__':
    """
    Run the application.
    """
    main()
