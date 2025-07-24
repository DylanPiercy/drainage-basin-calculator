import sys
from pathlib import Path

import utils.paths as p
from cli import print_begin, select_dataset, select_pipeline_order


def _set_dataset_path(choice: str):
    """
    Set the dataset path based on the user's choice.
    """
    try:
        p.set_dataset(choice)
    except KeyError as e:
        print(f"\n[DBC]: {e}")
        return False
    return True


def _run_cli():
    """
    Run the CLI.
    """
    pass


def _initialise_dirs():
    """
    Create the main directories for data, filled DEMs, and outputs.
    """
    print("[DBC]: Initialising directories...")

    p.DATA_DIR.mkdir(exist_ok=True)
    p.OUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[DBC]: Directories initialised.")


def _get_raw_dems():
    """
    Get all source DEMs from DATA_DIR.
    """
    dem_files = list(p.DATA_DIR.glob("*.tif"))
    if not dem_files:
        print(f"No DEM files found in {p.DATA_DIR}")
        sys.exit(1)
    return sorted(dem_files)


def main():
    """
    Main function to run the Drainage Basin Calculator.
    """
    # Print the welcome message
    print_begin()

    # Print the dataset selection menu
    dataset_choice = select_dataset()

    # Handle the dataset choice
    if dataset_choice == "9":
        print("\n[DBC]: Exiting...\n")
        return
    elif dataset_choice == "8":
        print("\n[DBC]: Using Custom Dataset: {p.DATA_DIR.name}\n")
    else:
        if not _set_dataset_path(dataset_choice):
            print("[DBC]: Exiting...\n")
            return
    
    print(f"\n[DBC]: Using dataset: {p.DATA_DIR.name}\n")

    # Print the pipeline order selection menu
    pipeline_choice = select_pipeline_order()

    # By default, do not use D8 or D-infinity
    to_use_d8 = False
    to_use_dinf = False
    # By default, stitch before filling
    stitch_first = True

    # Handle the pipeline order choice
    match pipeline_choice:
        case "1":
            to_use_d8 = True
            stitch_first = False
        case "2":
            to_use_d8 = True
        case "3":
            to_use_dinf = True
            stitch_first = False
        case "4":
            to_use_dinf = True
        case "5":
            print("\n[DBC]: Exiting...\n")
            return

    print("\n[DBC]: Starting Drainage Basin Calculator...\n")

    from data_processing import fill_dems, stitch_tiles
    from d_8 import compute_d8
    from d_infinity import compute_d_inf
    from delineation import delineate_d8_basin, delineate_dinf_basin
    from gui import create_master_map

    # Initialise directories
    _initialise_dirs()

    # The region name based on the dataset folder name
    region_name = p.DATA_DIR.name

    # Get raw DEM tiles
    raw_tiles = _get_raw_dems()

    # Run the data processing
    try:
        if stitch_first:
            # 1) Stitch the raw tiles together
            stitched_DEM = stitch_tiles(raw_tiles, region_name)
            if stitched_DEM is None:
                print("[EXITING]: Stitching failed")
                return

            # 2) Fill depressions in DEM
            filled_tiles = fill_dems([stitched_DEM])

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
                print("[EXITING]: Stitching failed")
                return

            # Set the tile for the D-algorithm
            tile_for_d_alg = stitched_DEM

        # The pipeline order is added to the region name,
        # prevents different pipeline orders overwriting basin GeoJSONs
        if stitch_first:
            region_name = f"{region_name}{p.STI_NOTIF_SUF}{p.FIL_NOTIF_SUF}"
        else:
            region_name = f"{region_name}{p.FIL_NOTIF_SUF}{p.STI_NOTIF_SUF}"

        # Run the D-algorithm
        if to_use_d8:
            # Compute D8 flow direction and accumulation on the tile for the D-algorithm
            dir_file, acc_file = compute_d8(tile_for_d_alg)

            # Delineate basins
            basins_geojson = delineate_d8_basin(dir_file, acc_file, region_name)

            # Create the master map for D8
            create_master_map(
                dem_path=tile_for_d_alg,
                dir_path=dir_file,
                acc_path=acc_file,
                basins_path=basins_geojson,
                method="d8"
            )

        elif to_use_dinf:
            # Compute D-Infinity flow direction and accumulation on the tile for the D-algorithm
            dir_file, acc_file = compute_d_inf(tile_for_d_alg)

            # Delineate basins
            basins_geojson = delineate_dinf_basin(dir_file, acc_file, region_name)

            # Create the master map for D-Infinity
            create_master_map(
                dem_path=tile_for_d_alg,
                dir_path=dir_file,
                acc_path=acc_file,
                basins_path=basins_geojson,
                method="dinf"
            )

        else:
            print("[EXITING]: No D-algorithm selected")
            return
    
    except (KeyboardInterrupt, ValueError, Exception) as e:
        print(f"{e}")
        return

    finally:
        print("\n[DBC]: Execution complete")
        print(f"[DBC]: Output maps saved to:\n   - {p.MAPS_DIR}\n")
        print("[DBC]: Drainage Basin Calculator closing...\n\n")


if __name__ == '__main__':
    main()
