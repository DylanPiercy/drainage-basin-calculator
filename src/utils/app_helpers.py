"""
app_helpers.py
~ App Helpers
Contains helper functions for the main app.py module.
"""
import sys
import time
import rasterio
import numpy as np

from pathlib import Path

import utils.paths as p
import utils.constants as c
from utils.constants import DATA_CELL_SIZE, LB
from cli import (select_dataset, select_pipeline_order,
                set_outlet_threshold, set_ocean_threshold,
                reprocess_data)


def set_dataset_path(choice: str):
    """
    Set the dataset path based on the user's choice.
    """
    try:
        p.set_dataset(choice)
    except KeyError as e:
        print(f"\n[DBC]: {e}")
        return False
    return True


def choose_dataset() -> str:
    """
    The user chooses the dataset.
    """
    # Print the dataset selection menu
    dataset_choice = select_dataset()

    custom_option_num = len(p.DATASETS_STRM3) + 1
    exit_option_num = len(p.DATASETS_STRM3) + 2

    # Handle the dataset choice
    if dataset_choice == f"{exit_option_num}":
        raise KeyboardInterrupt("\n[DBC]: Exiting...\n")
    elif dataset_choice == f"{custom_option_num}":
        print(f"\n[DBC]: Using Custom Dataset: {p.DATA_DIR.name}\n")
        return dataset_choice
    else:
        if not set_dataset_path(dataset_choice):
            raise ValueError("[DBC]: Exiting...\n")

    return dataset_choice


def choose_pipeline_order() -> tuple[bool, bool, bool]:
    """
    The user chooses the pipeline order.
    """
    # Print the pipeline order selection menu
    pipeline_choice = select_pipeline_order()

    # By default, do not use D8 or D-infinity
    to_use_d8 = False
    to_use_dinf = False
    # By default, stitch before filling
    stitch_first = True

    # Handle the pipeline order choice (designed for python 3.9 so cannot use 'match')     
    if pipeline_choice == "1":
        to_use_d8 = True
        stitch_first = False
    elif pipeline_choice == "2":
        to_use_d8 = True
    elif pipeline_choice == "3":
        to_use_dinf = True
        stitch_first = False
    elif pipeline_choice == "4":
        to_use_dinf = True
    else:
        raise KeyboardInterrupt("\n[DBC]: Exiting...\n")

    return to_use_d8, to_use_dinf, stitch_first


def choose_outlet_threshold():
    """
    The user chooses the outlet threshold.
    """
    outlet_threshold = set_outlet_threshold()
    if outlet_threshold != 0:
        c.OUTLET_THRESHOLD = outlet_threshold


def choose_ocean_threshold():
    """
    The user chooses the ocean threshold.
    """
    ocean_threshold = set_ocean_threshold()
    if ocean_threshold != 0:
        c.OCEAN_THRESHOLD = ocean_threshold


def initialise_dirs():
    """
    Create the main directories for data, filled DEMs, and outputs.
    """
    print("[DBC]: Initialising directories...")

    p.DATA_DIR.mkdir(exist_ok=True)
    p.OUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[DBC]: Directories initialised.\n")


def _get_raw_dems():
    """
    Get all source DEMs from DATA_DIR.
    """
    dem_files = list(p.DATA_DIR.glob("*.tif"))
    if not dem_files:
        print(f"No DEM files found in {p.DATA_DIR}")
        sys.exit(1)
    return sorted(dem_files)


def check_data_processed(stitch_first: bool, region_name: str) -> tuple[Path, float]:
    """
    Check if the data has already been processed.
    If so, prompt the user to reprocess or use the processed data.
    Start time is initialised after this response.
    """
    # Set the name of the required file to check for
    if stitch_first:
        tile_for_d_alg = p.FILLED_DIR / f"{region_name}{p.STI_NOTIF_SUF}{p.FILLED_SUF}"
    else:
        tile_for_d_alg = p.STITCHED_DIR / f"{region_name}{p.FIL_NOTIF_SUF}{p.STITCHED_SUF}"

    # Ensure the path is a Path object
    tile_for_d_alg = Path(tile_for_d_alg)

    response = True

    # Get user input for data reprocessing
    if tile_for_d_alg.exists():
        print(LB)
        response = reprocess_data()
        print(LB)

    # Record start time
    start_time = time.time()

    # Don't reprocess
    if not response:
        print("\n[DBC]: Data processing skipped, files already exist.")
        return tile_for_d_alg, start_time

    # Reprocess
    return _run_data_processing(stitch_first, region_name), start_time


def _run_data_processing(stitch_first: bool, region_name: str) -> Path:
    """
    Run the data processing in the order chosen by the user.
    """
    from data_processing import fill_dems, stitch_tiles

    raw_tiles = _get_raw_dems()

    if stitch_first:
        # Record start time for stitching
        stitch_start_time = time.time()

        # 1) Stitch the raw tiles together
        stitched_DEM = stitch_tiles(raw_tiles, region_name)
        if stitched_DEM is None:
            raise ValueError("[EXITING]: Stitching failed")

        # Record end time for stitching
        stitch_end_time = time.time()

        # Print elapsed time for stitching
        stitch_elapsed = stitch_end_time - stitch_start_time
        print(f"[DBC]: Stitching completed in {stitch_elapsed:.2f} seconds.")

        # Record start time for filling
        fill_start_time = time.time()

        # If the dataset is global, pad and crop for longitude only,
        # otherwise don't pad or crop (as no neighbours will exist)
        pad_crop = False
        pad_crop_long = False

        if p.DATA_DIR.name == "global_data_strm3":
            pad_crop_long = True

        # 2) Fill depressions in DEM
        filled_tiles = fill_dems([stitched_DEM], pad_crop=pad_crop, pad_crop_long=pad_crop_long)

        # Record end time for filling
        fill_end_time = time.time()

        # Print elapsed time for filling
        fill_elapsed = fill_end_time - fill_start_time
        print(f"[DBC]: Filling completed in {fill_elapsed:.2f} seconds.")

        # Set the tile for the D-algorithm (the first as the list is only one)
        tile_for_d_alg = filled_tiles[0]

    else:
        # Record start time for filling
        fill_start_time = time.time()

        # 1) Fill depressions in DEMs
        filled_tiles = fill_dems(raw_tiles)

        # Record end time for filling
        fill_end_time = time.time()

        # Print elapsed time for filling
        fill_elapsed = fill_end_time - fill_start_time
        print(f"[DBC]: Filling completed in {fill_elapsed:.2f} seconds.")

        # Record start time for stitching
        stitch_start_time = time.time()

        # Filled is added to the region name to show that the DEMs have been filled first,
        # creates clear map names 
        region_pipeline_name = f"{region_name}{p.FIL_NOTIF_SUF}"

        # 2) Stitch the filled tiles together
        stitched_DEM = stitch_tiles(filled_tiles, region_pipeline_name)
        if stitched_DEM is None:
            raise ValueError("[EXITING]: Stitching failed")

        # Record end time for stitching
        stitch_end_time = time.time()

        # Print elapsed time for stitching
        stitch_elapsed = stitch_end_time - stitch_start_time
        print(f"[DBC]: Stitching completed in {stitch_elapsed:.2f} seconds.")

        # Set the tile for the D-algorithm
        tile_for_d_alg = stitched_DEM
        
    return tile_for_d_alg


def count_land_mass(tile_for_d_alg: Path):
    """
    Count the number of land mass cells in the given tile.
    Convert the number of cells to km².
    """
    with rasterio.open(tile_for_d_alg) as src:
        data = src.read(1)
        nodata = src.nodata

    # Count cells that are not equal to nodata
    land_mass_cells = np.sum(data != nodata)
    land_mass_area_km2 = (land_mass_cells * (DATA_CELL_SIZE**2)) / 1000000

    print(f"\n[DBC]: Number of land mass cells: {land_mass_cells}")
    print(f"[DBC]: Land mass area: {land_mass_area_km2:.2f} km²")


def run_d_algorithm(tile_for_d_alg: Path, to_use_d8: bool, to_use_dinf: bool, region_name: str):
    """
    Run the D-algorithm chosen by the user.
    """
    from d_algorithms import compute_d_alg
    from mapping import create_master_map

    # Run the D-algorithm
    if to_use_d8:
        from delineation import delineate_d8_basins

        # Record start time for D8 processing
        d8_start_time = time.time()

        # Compute D8 flow direction and accumulation on the tile for the D-algorithm
        dir_file, acc_file, r_rows, r_cols = compute_d_alg(tile_for_d_alg, "d8")

        # Record end time for D8 processing
        d8_end_time = time.time()

        # Print elapsed time for D8 processing
        d8_elapsed = d8_end_time - d8_start_time
        print(f"[DBC]: D8 processing completed in {d8_elapsed:.2f} seconds.")

        # Record start time for basin delineation
        basin_start_time = time.time()

        # Delineate basins
        try:
            basins_geojson = delineate_d8_basins(r_rows, r_cols, acc_file, region_name)
        except ValueError as e:
            print(f"{e}")
            basins_geojson = None

        # Record end time for basin delineation
        basin_end_time = time.time()

        # Print elapsed time for basin delineation
        basin_elapsed = basin_end_time - basin_start_time
        print(f"[DBC]: Basin delineation completed in {basin_elapsed:.2f} seconds.")

        # Record start time for map creation
        map_start_time = time.time()

        # Create the master map for D8
        create_master_map(
            dem_path=tile_for_d_alg,
            dir_path=dir_file,
            acc_path=acc_file,
            basins_path=basins_geojson,
            method="d8"
        )

        # Record end time for map creation
        map_end_time = time.time()

        # Print elapsed time for map creation
        map_elapsed = map_end_time - map_start_time
        print(f"[DBC]: Map creation completed in {map_elapsed:.2f} seconds.")

    elif to_use_dinf:
        from delineation import delineate_dinf_basins

        # Record start time for D-Infinity processing
        dinf_start_time = time.time()

        # Compute D-Infinity flow direction and accumulation on the tile for the D-algorithm
        dir_file, acc_file, recs1, recs2 = compute_d_alg(tile_for_d_alg, "dinf")

        # Record end time for D-Infinity processing
        dinf_end_time = time.time()

        # Print elapsed time for D-Infinity processing
        dinf_elapsed = dinf_end_time - dinf_start_time
        print(f"[DBC]: D-Infinity processing completed in {dinf_elapsed:.2f} seconds.")

        # Record start time for basin delineation
        basin_start_time = time.time()

        # Delineate basins
        try:
            basins_geojson = delineate_dinf_basins(recs1, recs2, acc_file, region_name)
        except ValueError as e:
            print(f"{e}")
            basins_geojson = None

        # Record end time for basin delineation
        basin_end_time = time.time()

        # Print elapsed time for basin delineation
        basin_elapsed = basin_end_time - basin_start_time
        print(f"[DBC]: Basin delineation completed in {basin_elapsed:.2f} seconds.")

        # Record start time for map creation
        map_start_time = time.time()

        # Create the master map for D-Infinity
        create_master_map(
            dem_path=tile_for_d_alg,
            dir_path=dir_file,
            acc_path=acc_file,
            basins_path=basins_geojson,
            method="dinf"
        )

        # Record end time for map creation
        map_end_time = time.time()

        # Print elapsed time for map creation
        map_elapsed = map_end_time - map_start_time
        print(f"[DBC]: Map creation completed in {map_elapsed:.2f} seconds.")

    else:
        raise ValueError("[EXITING]: No D-algorithm selected")
