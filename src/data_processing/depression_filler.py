import whitebox

from pathlib import Path

from utils.paths import FILLED_SUF, FILLED_DIR, DATA_DIR, TEMP_DIR, TEMP_SUF
from .df_helpers import *


# TODO: Set delete_original in clean_up() to True after testing is complete
def _fill_single_dem(dem_path: Path, wbt: whitebox.WhiteboxTools) -> bool:
    """
    Fills depressions in a single DEM file using padding from neighbours.
    """
    # DEBUG
    with rasterio.open(dem_path) as src:
        org_rows, org_cols = src.height, src.width
        print(f"[DEBUG]: DEM shape ({org_rows} x {org_cols}) for {dem_path}")
    src.close()

    # Define the output files and paths
    out_path = FILLED_DIR / f"{dem_path.stem}{FILLED_SUF}"

    # Delete the output file if it already exists    
    if not check_existence(out_path):
        return False
    
    # Pad the original DEM
    padded_dem, org_profile, padded_transform, nodata = pad_dem(dem_path)

    # Save the temporary padded dem file for processing
    padded_dem_path = save_padded_dem(dem_path, org_profile, padded_dem, padded_transform)
    if padded_dem_path is None:
        return False

    # Correct mask for any missing values
    # if not correct_mask(padded_dem_path):
    #     clean_up(None, [padded_dem_path])
    #     return False

    # Fill the depressions in the DEM using WhiteboxTools
    if not wbt_fill(wbt, padded_dem_path, out_path):
        clean_up(None, [padded_dem_path])
        return False

    # Crop the padded filled DEM
    if not crop_dem(out_path):
        clean_up(None, [padded_dem_path])
        return False

    # After successful filling, clean up.
    clean_up(dem_path, [padded_dem_path])

    return True


def fill_dems():
    """
    Main function to fill depressions in all DEM files found in the data directory.
    """
    print("\nFiller [INFO]: Starting depression filler...\n")

    # Ensure data directory exists
    if not DATA_DIR.exists():
        print(f"\nFiller [ERROR]: Data directory does not exist:\n   - {DATA_DIR}")
        print("Filler [EXITING]: Please ensure the data directory is set up correctly.\n")
        return

    # Initialize WhiteboxTools
    wbt = init_wbt()
    if wbt is None:
        print("\nFiller [EXITING]: Failed to initialise WhiteboxTools\n")
        return

    # Ensure necessary directories exist
    FILLED_DIR.mkdir(exist_ok=True)
    TEMP_DIR.mkdir(exist_ok=True)

    # Find all DEM files in the data directory
    dem_files = list(DATA_DIR.glob("*.tif"))
    if not dem_files:
        print(f"\nFiller [EXITING]: No DEM files found in:\n   - {DATA_DIR}\n")
        return

    print(f"Filler [INFO]: Found {len(dem_files)} DEM files requiring processing in:\n   - {DATA_DIR}\n")

    # Initialise counters
    successful_files, total_files = 0, len(dem_files)

    # Process each DEM file
    try:
        for i, dem_path in enumerate(dem_files):
            print(f"\nINFO: Processing DEM [{i+1}/{total_files}] -> {dem_path.name}")
            if _fill_single_dem(dem_path, wbt):
                successful_files += 1
    
    except KeyboardInterrupt:
        print("\n\nFiller [EXITING]: Process interrupted by user\n")
        raise KeyboardInterrupt

    except Exception as e:
        print(f"\n\nFiller [EXITING]: An unexpected error occurred during processing:\n   ERROR: {e}\n")

    finally:
        # Final cleanup of temporary directory
        final_cleanup()

        print(f"Filler [DONE]: Successfully processed [{successful_files} / {total_files}] DEMs")
        print(f"Filler [DONE]: Filled DEMs saved to:\n   - {FILLED_DIR}\n")
