"""
app.py
~ Main application file.
This module contains the main function to run the Drainage Basin Calculator.
"""
import time
import utils.paths as p

from cli import print_begin
from utils.constants import LB
from drainage_basin_calculator.main_helpers import (
    choose_dataset,
    choose_pipeline_order,
    choose_outlet_threshold,
    choose_ocean_threshold,
    initialise_dirs,
    check_data_processed,
    count_land_mass,
    run_d_algorithm
)


def main():
    """
    Main function to run the Drainage Basin Calculator.
    """
    # Set the success flag to True initially
    success = True

    # Print the welcome message
    print_begin()
    print(LB)

    # Choose the dataset
    try:
        dataset_choice = choose_dataset()
    except (KeyboardInterrupt, ValueError) as e:
        print(f"{e}")
        success = False
        return

    # Choose the pipeline order
    try:
        to_use_d8, to_use_dinf, stitch_first = choose_pipeline_order()
    except KeyboardInterrupt as e:
        print(f"{e}")
        success = False
        return

    # Choose the outlet threshold
    choose_outlet_threshold()

    # Choose the ocean threshold
    choose_ocean_threshold()

    # Download the dataset if it is not already downloaded (as long as it isn't a custom dataset)
    if dataset_choice != "8":
        try:
            if not p.check_ds_downloaded(dataset_choice):
                from downloader import manage_dataset
                manage_dataset(dataset_choice)
        except (EnvironmentError, FileNotFoundError, RuntimeError, ValueError) as e:
            print(f"{e}")
            success = False
            return

    print(f"{LB}\n\n[DBC]: Starting Drainage Basin Calculator...\n")

    # Initialise directories
    initialise_dirs()

    # The region name based on the dataset folder name
    region_name = p.DATA_DIR.name

    # This ensures start time is bound. Start time is rewritten after data reprocessing cli menu
    start_time = time.time()

    try:
        # Run the data processing if necessary
        tile_for_d_alg, start_time = check_data_processed(stitch_first, region_name)

        # Count land mass of land cells
        count_land_mass(tile_for_d_alg)

        # The pipeline order is added to the region name,
        # prevents different pipeline orders overwriting basin GeoJSONs
        if stitch_first:
            region_name = f"{region_name}{p.STI_NOTIF_SUF}{p.FIL_NOTIF_SUF}"
        else:
            region_name = f"{region_name}{p.FIL_NOTIF_SUF}{p.STI_NOTIF_SUF}"

        # Run the D-Algorithm
        run_d_algorithm(tile_for_d_alg, to_use_d8, to_use_dinf, region_name)
    
    except (KeyboardInterrupt, ValueError, Exception) as e:
        print(f"{e}")
        success = False
        return

    finally:
        # Compute elapsed time
        elapsed = time.time() - start_time

        # Print the final messages based on success or failure
        if not success:
            print("\n[DBC]: Execution failed. Please check the error messages above.")
            print(f"[DBC]: Total execution time: {elapsed:.2f} seconds.\n")
        else:
            print("\n[DBC]: Execution finished.")
            print(f"[DBC]: Total execution time: {elapsed:.2f} seconds.")
            print(f"[DBC]: Output maps saved to:\n   - {p.MAPS_DIR}\n")
        
        print("[DBC]: Drainage Basin Calculator closing...\n\n")


if __name__ == '__main__':
    """
    Run the main function when this script is executed.
    """
    main()
