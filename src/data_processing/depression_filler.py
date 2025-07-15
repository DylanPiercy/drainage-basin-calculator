import sys
import whitebox
import rasterio
import numpy as np

from pathlib import Path
from scipy import ndimage

from src.utils.paths import FILLED_SUF, FILLED_DIR, DATA_DIR, TEMP_DIR

def _init_wbt():
    """
    Initializes WhiteboxTools for processing DEM files.
    """
    try:
        print("INFO: Initialising WhiteboxTools for new process...")
        wbt = whitebox.WhiteboxTools()
        wbt.max_procs = -1
        wbt.verbose = False
        return wbt
    except Exception as e:
        print(f"ERROR: An error occured when initialising Whitebox Tools:\nERROR: {e}")
        return None


def _wbt_callback(msg):
    """
    Callback function for WhiteboxTools to handle progress messages.
    """
    if not "%" in msg:
        print(msg, flush=True)


def _fill_single_dem(dem_path: Path, wbt: whitebox.WhiteboxTools) -> bool:
    """
    Fills depressions in a single DEM file, reapplies mask and deletes original DEM.
     Returns True on success, False on failure.
    """
    out_name = dem_path.stem + FILLED_SUF
    out_file = FILLED_DIR / out_name

    # If filled DEM exists, delete original and skip processing.
    if out_file.exists():
        print(f"Skipping [Msg 1/2]: Filled DEM already exists -> {out_file.name} ")
        try:
            dem_path.unlink()
            print(f"Skipping [Msg 2/2]: Deleted original DEM -> {dem_path.name}")
            return True
        except OSError as e:
            print(f"Skipping [ERROR]: Error deleting original DEM -> {dem_path.name}:\n   ERROR: {e}")
            return False

    # Read the original DEM to check if it's all ocean
    print(f"Filling [Msg 0/4]: Reading DEM to create ocean mask -> {dem_path.name}")
    try:
        with rasterio.open(dem_path) as src:
            profile = src.profile
            orig_arr = src.read(1)
            orig_nodata = src.nodata
    except Exception as e:
        print(f"Filling [ERROR]: Could not read {dem_path.name}:\n   ERROR: {e}")
        return False
    
    # Create the ocean mask
    ocean_mask = (orig_arr == orig_nodata) | (orig_arr <= 0)
    orig_arr[ocean_mask] = orig_nodata

    # If all pixels are True in the mask, the tile is 100% ocean
    if np.all(ocean_mask):
        print(f"Skipping [Msg 1/2]: Original DEM is 100% ocean -> {dem_path.name}")
        try:
            dem_path.unlink()
            print(f"Skipping [Msg 2/2]: Deleted original DEM -> {dem_path.name}")
            return True
        except OSError as e:
            print(f"Skipping [ERROR]: Error deleting original DEM -> {dem_path.name}:\n   ERROR: {e}")
            return False
    
    # Define a path for the temporary file
    temp_input_dem = TEMP_DIR / (dem_path.stem + "_temp.tif")

    # Write the pre-masked data to the temporary file
    with rasterio.open(temp_input_dem, 'w', **profile) as dst:
        dst.write(orig_arr, 1)


    print(f"Filling [Msg 1/4]: Filling DEM -> {dem_path.name}")
    try:
        # Fill depressions with WhiteboxTools
        wbt.fill_depressions(
            dem=str(temp_input_dem),
            output=str(out_file),
            callback=_wbt_callback
            )

        print(f"Filling [Msg 2/4]: Filled DEM and saved file -> {out_file.name}")

        # Restore ocean and nodata areas in the filled DEM
        with rasterio.open(out_file, 'r+') as dst:
            arr = dst.read(1)
            nod = dst.nodata

            kernel = np.ones((3, 3), dtype=int)
            land_neighbors = ndimage.convolve(~ocean_mask, kernel, mode='constant', cval=0)
            coastal_ocean = ocean_mask & (land_neighbors > 0)

            arr[coastal_ocean] = 0
            arr[ocean_mask & ~coastal_ocean] = nod
            dst.write(arr, 1)
        
        print(f"Filling [Msg 3/4]: Reapplied mask to filled DEM -> {out_file.name}")

        # After successful filling, delete the original DEM.
        try:
            temp_input_dem.unlink()
            dem_path.unlink()
            print(f"Filling [Msg 4/4]: Deleted original DEM -> {dem_path.name}")
            return True
        except OSError as e:
            print(f"Filling [ERROR]: Error deleting original DEM -> {dem_path.name}\n   ERROR: {e}")
            return False

    except Exception as e:
        print(f"Filling [ERROR]: Error filling {dem_path.name}\n   ERROR: {e}")
        return False


def fill_dems():
    """
    Finds all DEMs and processes them in parallel using a process pool.
    """
    print("\nStarting depression filling process...\n")

    wbt = _init_wbt()

    if wbt is None:
        print("EXITING: Failed to initialise WhiteboxTools.")
        return

    FILLED_DIR.mkdir(exist_ok=True)
    TEMP_DIR.mkdir(exist_ok=True)
    dem_files = list(DATA_DIR.glob("*.tif"))

    if not dem_files:
        print(f"EXITING: No DEM files found in:\n   - {DATA_DIR}")
        return

    print(f"STARTING: Found {len(dem_files)} DEM files requiring processing in:\n   - {DATA_DIR}\n")

    successful_files = 0
    total_files = len(dem_files)

    try:
        for i, dem_path in enumerate(dem_files):
            print(f"\nINFO: Processing DEM [{i + 1}/{total_files}]: {dem_path.name}")
            if _fill_single_dem(dem_path, wbt):
                successful_files += 1
    
    except KeyboardInterrupt:
        print("\n\nEXITING: Process interrupted by user.")

    finally:
        print(f"\n\nDONE: All tasks complete. Successfully processed [{successful_files} / {total_files}] DEMs.")
        print(f"DONE: Filled DEMs saved to:\n   - {FILLED_DIR}\n")


if __name__ == "__main__":
    """
    Run the depression filling process for all DEM files in parallel.
    """
    fill_dems()
