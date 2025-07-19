import whitebox
import rasterio
import numpy as np

from pathlib import Path
from scipy import ndimage

from utils.paths import FILLED_SUF, FILLED_DIR, DATA_DIR, TEMP_DIR, TEMP_SUF

from .df_helpers import *


def _restore_mask(out_file: Path, ocean_mask: np.ndarray) -> bool:
    """
    Restores the ocean mask to the filled DEM.
    """
    print(f"Filling [Msg 4/5]: Restoring ocean mask to filled DEM -> {out_file.name}")
    try:
        with rasterio.open(out_file, 'r+') as dst:
            arr = dst.read(1)
            nod = dst.nodata

            kernel = np.ones((3, 3), dtype=int)
            land_neighbors = ndimage.convolve(~ocean_mask, kernel, mode='constant', cval=0)
            coastal_ocean = ocean_mask & (land_neighbors > 0)

            arr[coastal_ocean] = 0
            arr[ocean_mask & ~coastal_ocean] = nod
            dst.write(arr, 1)

            arr[ocean_mask] = nod
            dst.write(arr, 1)

        print(f"Filling [Msg 5/5]: Restored ocean mask to filled DEM -> {out_file.name}")
        return True

    except Exception as e:
        print(f"Filling [ERROR]: Error restoring mask -> {out_file.name}\n   ERROR: {e}")
        return False



# TODO: Set delete_original in clean_up() to True after testing is complete
def _fill_single_dem(dem_path: Path, wbt: whitebox.WhiteboxTools) -> bool:
    """
    Fills depressions in a single DEM file using padding from neighbours.
    """
    # Define the output files and paths
    out_file = dem_path.stem + FILLED_SUF
    out_path = FILLED_DIR / out_file
    temp_out_file = dem_path.stem + TEMP_SUF
    temp_out_path = TEMP_DIR / temp_out_file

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


def fill_dems():
    """
    Main function to fill depressions in all DEM files found in the data directory.
    """
    print("\nINFO: Starting depression filler...\n")

    # Ensure data directory exists
    if not DATA_DIR.exists():
        print(f"\nERROR: Data directory does not exist:\n   - {DATA_DIR}")
        print("EXITING: Please ensure the data directory is set up correctly.\n")
        return

    # Initialize WhiteboxTools
    wbt = init_wbt()
    if wbt is None:
        print("\nEXITING: Failed to initialise WhiteboxTools\n")
        return

    # Ensure necessary directories exist
    FILLED_DIR.mkdir(exist_ok=True)
    TEMP_DIR.mkdir(exist_ok=True)

    # Find all DEM files in the data directory
    dem_files = list(DATA_DIR.glob("*.tif"))
    if not dem_files:
        print(f"\nEXITING: No DEM files found in:\n   - {DATA_DIR}\n")
        return

    print(f"STARTING: Found {len(dem_files)} DEM files requiring processing in:\n   - {DATA_DIR}\n")

    # Initialise counters
    successful_files, total_files = 0, len(dem_files)

    # Process each DEM file
    try:
        for i, dem_path in enumerate(dem_files):
            print(f"\nINFO: Processing DEM [{i+1}/{total_files}] -> {dem_path.name}")
            if _fill_single_dem(dem_path, wbt):
                successful_files += 1
    
    except KeyboardInterrupt:
        print("\n\nEXITING: Process interrupted by user\n")

    except Exception as e:
        print(f"\n\nEXITING: An unexpected error occurred during processing:\n   ERROR: {e}\n")

    finally:
        print(f"\nDONE: Successfully processed [{successful_files} / {total_files}] DEMs")
        print(f"DONE: Filled DEMs saved to:\n   - {FILLED_DIR}\n")

        # Final cleanup of temporary directory
        final_cleanup()
