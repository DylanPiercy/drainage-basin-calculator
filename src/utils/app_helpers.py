"""
app_helpers.py
~ App Helpers
Contains helper functions for the main app.py module.
"""
import sys

from pathlib import Path

import utils.paths as p
from cli import select_dataset, select_pipeline_order, set_outlet_threshold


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

    # Handle the dataset choice
    if dataset_choice == "9":
        raise KeyboardInterrupt("\n[DBC]: Exiting...\n")
    elif dataset_choice == "8":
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
        import utils.constants as c
        c.OUTLET_THRESHOLD = outlet_threshold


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


def run_data_processing(stitch_first: bool, region_name: str) -> Path:
    """
    Run the data processing in the order chosen by the user.
    """
    from data_processing import fill_dems, stitch_tiles

    raw_tiles = _get_raw_dems()

    if stitch_first:
        # 1) Stitch the raw tiles together
        stitched_DEM = stitch_tiles(raw_tiles, region_name)
        if stitched_DEM is None:
            raise ValueError("[EXITING]: Stitching failed")

        # If the dataset is global, pad and crop for longitude only,
        # otherwise don't pad or crop (as no neighbours will exist)
        pad_crop = False
        pad_crop_long = False

        if p.DATA_DIR.name == "global_data_strm3":
            pad_crop_long = True

        # 2) Fill depressions in DEM
        filled_tiles = fill_dems([stitched_DEM], pad_crop=pad_crop, pad_crop_long=pad_crop_long)

        # Set the tile for the D-algorithm (the first as the list is only one)
        tile_for_d_alg = filled_tiles[0]

    else:
        # 1) Fill depressions in DEMs
        filled_tiles = fill_dems(raw_tiles)

        # Filled is added to the region name to show that the DEMs have been filled first,
        # creates clear map names 
        region_pipeline_name = f"{region_name}{p.FIL_NOTIF_SUF}"

        # 2) Stitch the filled tiles together
        stitched_DEM = stitch_tiles(filled_tiles, region_pipeline_name)
        if stitched_DEM is None:
            raise ValueError("[EXITING]: Stitching failed")

        # Set the tile for the D-algorithm
        tile_for_d_alg = stitched_DEM
        
    return tile_for_d_alg


def run_d_algorithm(tile_for_d_alg: Path, to_use_d8: bool, to_use_dinf: bool, region_name: str):
    """
    Run the D-algorithm chosen by the user.
    """
    from d_algorithms import compute_d_alg
    from mapping import create_master_map

    # Run the D-algorithm
    if to_use_d8:
        from delineation import delineate_d8_basins

        # Compute D8 flow direction and accumulation on the tile for the D-algorithm
        dir_file, acc_file, r_rows, r_cols = compute_d_alg(tile_for_d_alg, "d8")

        # Delineate basins
        try:
            basins_geojson = delineate_d8_basins(r_rows, r_cols, acc_file, region_name)
        except ValueError as e:
            print(f"{e}")
            basins_geojson = None

        # Create the master map for D8
        create_master_map(
            dem_path=tile_for_d_alg,
            dir_path=dir_file,
            acc_path=acc_file,
            basins_path=basins_geojson,
            method="d8"
        )

    elif to_use_dinf:
        from delineation import delineate_dinf_basins

        # Compute D-Infinity flow direction and accumulation on the tile for the D-algorithm
        dir_file, acc_file, recs1, recs2 = compute_d_alg(tile_for_d_alg, "dinf")

        # Delineate basins
        try:
            basins_geojson = delineate_dinf_basins(recs1, recs2, acc_file, region_name)
        except ValueError as e:
            print(f"{e}")
            basins_geojson = None

        # Create the master map for D-Infinity
        create_master_map(
            dem_path=tile_for_d_alg,
            dir_path=dir_file,
            acc_path=acc_file,
            basins_path=basins_geojson,
            method="dinf"
        )

    else:
        raise ValueError("[EXITING]: No D-algorithm selected")
