import whitebox

from pathlib import Path

from utils.paths import FILLED_SUF, FILLED_DIR, DATA_DIR, TEMP_DIR, TEMP_SUF
from .df_helpers import *


# TODO: Set delete_original in clean_up() to True after testing is complete
def _fill_single_dem(dem_path: Path, wbt: whitebox.WhiteboxTools) -> bool:
    """
    Fills depressions in a single DEM file using padding from neighbours.
    """
    # Define the output files and paths
    out_path = FILLED_DIR / f"{dem_path.stem}{FILLED_SUF}"
    temp_out_path = TEMP_DIR / f"{dem_path.stem}{TEMP_SUF}"

    # Delete the output file if it already exists    
    if not check_existence(out_path):
        return False
    
    # Pad the original DEM
    padded_dem, org_profile, padded_transform, org_nodata = pad_dem(dem_path)
    org_profile['nodata'] = org_nodata

    # Save the temporary padded dem file for processing
    padded_dem_path = save_padded_dem(dem_path, org_profile, padded_dem, padded_transform)
    if padded_dem_path is None:
        return False

    # Create ocean mask and validate
    print(f"Masking [Msg 1/2]: Masking ocean in padded DEM -> {padded_dem_path.name}")
    ocean_mask = (padded_dem == org_nodata) | (padded_dem == 0)
    padded_dem[ocean_mask] = org_nodata
    print(f"Masking [Msg 2/2]: Ocean mask applied to padded DEM -> {padded_dem_path.name}")

    # Fill the depressions in the DEM using WhiteboxTools
    if not wbt_fill(wbt, padded_dem_path, temp_out_path):
        return False

    # Crop the padded filled DEM
    cropped_dem, org_nodata = crop_dem(temp_out_path)
    if cropped_dem is None:
        return False

    # Save the cropped filled DEM
    if not save_dem(cropped_dem, out_path, org_profile, org_nodata):
        clean_up(dem_path, [padded_dem_path, temp_out_path], delete_org=False)
        return False

    # After successful filling, clean up.
    clean_up(dem_path, [padded_dem_path, temp_out_path], delete_org=False)

    return True


def _fill_single_dem_org(dem_path: Path, wbt: whitebox.WhiteboxTools) -> bool:
    """
    Fills depressions in a single DEM file using padding from neighbours.
    This function is used for the original method of filling depressions.
    """
    # Define the output files and paths
    out_file = dem_path.stem + FILLED_SUF
    out_path = FILLED_DIR / out_file

    # Delete the output file if it already exists    
    if not check_existence(out_path):
        return False
    
    # Read the original DEM
    dem, nodata, transform, profile = read_dem(dem_path)
    profile['nodata'] = nodata

    ocean_mask = (dem == nodata) | (dem == 0)

    # Applies the ocean mask before filling the DEM
    if not apply_mask(dem_path, ocean_mask):
        return False
    
    # Fill the depressions in the DEM using WhiteboxTools
    if not wbt_fill(wbt, dem_path, out_path):
        return False

    return True


def fill_dems():
    """
    Main function to fill depressions in all DEM files found in the data directory.
    """
    print("\nDepression Filler [INFO]: Starting depression filler...\n")

    # Ensure data directory exists
    if not DATA_DIR.exists():
        print(f"\nDepression Filler [ERROR]: Data directory does not exist:\n   - {DATA_DIR}")
        print("Depression Filler [EXITING]: Please ensure the data directory is set up correctly.\n")
        return

    # Initialize WhiteboxTools
    wbt = init_wbt()
    if wbt is None:
        print("\nDepression Filler [EXITING]: Failed to initialise WhiteboxTools\n")
        return

    # Ensure necessary directories exist
    FILLED_DIR.mkdir(exist_ok=True)
    TEMP_DIR.mkdir(exist_ok=True)

    # Find all DEM files in the data directory
    dem_files = list(DATA_DIR.glob("*.tif"))
    if not dem_files:
        print(f"\nDepression Filler [EXITING]: No DEM files found in:\n   - {DATA_DIR}\n")
        return

    print(f"Depression Filler [STARTING]: Found {len(dem_files)} DEM files requiring processing in:\n   - {DATA_DIR}\n")

    # Initialise counters
    successful_files, total_files = 0, len(dem_files)

    # Process each DEM file
    try:
        for i, dem_path in enumerate(dem_files):
            print(f"\nINFO: Processing DEM [{i+1}/{total_files}] -> {dem_path.name}")
            if _fill_single_dem_org(dem_path, wbt):
                successful_files += 1
    
    except KeyboardInterrupt:
        print("\n\nDepression Filler [EXITING]: Process interrupted by user\n")
        raise KeyboardInterrupt

    except Exception as e:
        print(f"\n\nDepression Filler [EXITING]: An unexpected error occurred during processing:\n   ERROR: {e}\n")

    finally:
        # Final cleanup of temporary directory
        final_cleanup()

        print(f"Depression Filler [DONE]: Successfully processed [{successful_files} / {total_files}] DEMs")
        print(f"Depression Filler [DONE]: Filled DEMs saved to:\n   - {FILLED_DIR}\n")
