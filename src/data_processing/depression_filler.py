import shutil
import whitebox
import rasterio
import numpy as np
from numba import njit

from collections import deque
from pathlib import Path
from scipy import ndimage

from .tile_finder import read_tile_with_padding
from src.utils.paths import FILLED_SUF, FILLED_DIR, DATA_DIR, TEMP_DIR, TEMP_SUF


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


def _validate_existance(out_file: Path, dem_path: Path) -> bool:
    """
    Validates if the filled DEM already exists and deletes the original DEM if it does.
    """
    if out_file.exists():
        print(f"Skipping [Msg 1/2]: Filled DEM already exists -> {out_file.name} ")
        try:
            dem_path.unlink()
            print(f"Skipping [Msg 2/2]: Deleted original DEM -> {dem_path.name}")
            return True
        except OSError as e:
            print(f"Deleting [ERROR]: Error deleting original DEM -> {dem_path.name}:\n   ERROR: {e}")
            return False

    return None


# def _create_ocean_mask(dem_path: Path):
#     """
#     Reads a DEM file and creates a mask for ocean areas.
#     """
#     try:
#         with rasterio.open(dem_path) as src:
#             profile = src.profile
#             orig_arr = src.read(1)
#             orig_nodata = src.nodata
            
#             if orig_nodata is None:
#                 return profile, orig_arr, np.zeros(orig_arr.shape, dtype=bool)

#     except rasterio.errors.RasterioIOError as e:
#         print(f"Rasterio [ERROR]: Could not read {dem_path.name}:\n   ERROR: {e}")
#         return None, None, None
    
#     # Create the ocean mask
#     ocean_mask = (orig_arr == orig_nodata) | (orig_arr == 0)
#     orig_arr[ocean_mask] = orig_nodata

#     return profile, orig_arr, ocean_mask


@njit
def _numba_flood_fill(dem_array, ocean_mask):
    """
    Performs a Numba-optimized flood-fill to identify contiguous ocean cells.
    """
    nrows, ncols = dem_array.shape
    # Numba doesn't support deque, so we implement a queue with a NumPy array
    q = np.empty((nrows * ncols, 2), dtype=np.int32)
    head, tail = 0, 0

    # Find all '0' elevation cells on the border and use them as seeds
    for i in range(nrows):
        if dem_array[i, 0] == 0 and not ocean_mask[i, 0]:
            q[tail] = (i, 0); tail += 1; ocean_mask[i, 0] = True
        if dem_array[i, ncols - 1] == 0 and not ocean_mask[i, ncols - 1]:
            q[tail] = (i, ncols - 1); tail += 1; ocean_mask[i, ncols - 1] = True
            
    for j in range(ncols):
        if dem_array[0, j] == 0 and not ocean_mask[0, j]:
            q[tail] = (0, j); tail += 1; ocean_mask[0, j] = True
        if dem_array[nrows - 1, j] == 0 and not ocean_mask[nrows - 1, j]:
            q[tail] = (nrows - 1, j); tail += 1; ocean_mask[nrows - 1, j] = True

    # Perform the flood-fill
    while head < tail:
        r, c = q[head]; head += 1
        # Check 4 neighbors (North, South, East, West)
        for dr, dc in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
            nr, nc = r + dr, c + dc
            if 0 <= nr < nrows and 0 <= nc < ncols and not ocean_mask[nr, nc] and dem_array[nr, nc] == 0:
                ocean_mask[nr, nc] = True
                q[tail] = (nr, nc); tail += 1
    
    return ocean_mask


def _create_ocean_mask(dem_array: np.ndarray, profile: dict):
    """
    Creates an ocean mask by calling a Numba-optimized flood-fill function.
    """
    nodata = profile.get('nodata')
    nrows, ncols = dem_array.shape
    ocean_mask = np.zeros((nrows, ncols), dtype=bool)
    
    # Include original nodata values in the final mask
    if nodata is not None:
        ocean_mask[dem_array == nodata] = True

    # Call the fast, Numba-compiled function
    ocean_mask = _numba_flood_fill(dem_array, ocean_mask)
    
    # Prepare array for processing by setting masked areas to nodata
    processing_nodata = nodata if nodata is not None else -9999
    profile['nodata'] = processing_nodata
    dem_array[ocean_mask] = processing_nodata

    return profile, dem_array, ocean_mask

    
def _validate_land(ocean_mask: np.ndarray, dem_path: Path) -> bool:
    """
    Validates if the DEM is entirely ocean and deletes it if so.
    """
    if np.all(ocean_mask):
        print(f"Skipping [Msg 1/2]: Original DEM is 100% ocean -> {dem_path.name}")

        try:
            dem_path.unlink()
            print(f"Skipping [Msg 2/2]: Deleted original DEM -> {dem_path.name}")
            return True
        except OSError as e:
            print(f"Skipping [ERROR]: Error deleting original DEM -> {dem_path.name}:\n   ERROR: {e}")
            return False
        
    return None


def _create_temp_file(dem_path: Path, profile: dict, orig_arr: np.ndarray) -> Path:
    """
    Creates a temporary file for processing the DEM.
    """
    # Define a path for the temporary file
    temp_input_dem = TEMP_DIR / (dem_path.stem + TEMP_SUF)

    # Write the pre-masked data to the temporary file
    with rasterio.open(temp_input_dem, 'w', **profile) as dst:
        dst.write(orig_arr, 1)

    return temp_input_dem


def _wbt_fill(wbt: whitebox.WhiteboxTools, temp_input_dem: Path, out_file: Path) -> bool:
    """
    Fills depressions in the DEM using WhiteboxTools.
    """
    try:
        wbt.fill_depressions(
            dem=str(temp_input_dem),
            output=str(out_file),
            callback=_wbt_callback
        )

        print(f"Filling [Msg 3/5]: Filled DEM and saved file -> {out_file.name}")
        return True
    
    except whitebox.WhiteboxToolError as e:
        print(f"Filling [ERROR]: Error filling DEM -> {temp_input_dem.name}\n   ERROR: {e}")
        return False


def _restore_mask(out_file: Path, ocean_mask: np.ndarray) -> bool:
    """
    Restores the ocean mask to the filled DEM.
    """
    print(f"Filling [Msg 4/5]: Restoring ocean mask to filled DEM -> {out_file.name}")
    try:
        with rasterio.open(out_file, 'r+') as dst:
            arr = dst.read(1)
            nod = dst.nodata

            # kernel = np.ones((3, 3), dtype=int)
            # land_neighbors = ndimage.convolve(~ocean_mask, kernel, mode='constant', cval=0)
            # coastal_ocean = ocean_mask & (land_neighbors > 0)

            # arr[coastal_ocean] = 0
            # arr[ocean_mask & ~coastal_ocean] = nod
            # dst.write(arr, 1)

            arr[ocean_mask] = nod
            dst.write(arr, 1)

        print(f"Filling [Msg 5/5]: Restored ocean mask to filled DEM -> {out_file.name}")
        return True

    except Exception as e:
        print(f"Filling [ERROR]: Error restoring mask -> {out_file.name}\n   ERROR: {e}")
        return False


# TODO: Uncomment the deletiong of the original DEM after testing
def _clean_up(dem_file: Path, temp_file_1: Path, temp_file_2: Path) -> bool:
    """
    Cleans up temporary files and original DEM after processing.
    """
    try:
        temp_file_1.unlink()
        temp_file_2.unlink()
        print(f"Clean Up [Msg 1/2]: Deleted temporary DEMs -> {temp_file_1.name} -> {temp_file_2.name}")
    except OSError as e:
        print(f"Clean Up [ERROR]: Error deleting tempory DEM -> {temp_file_1.name}\n   ERROR: {e}")
        return False
    
    try:
        # dem_file.unlink()
        # print(f"Clean Up [Msg 2/2]: Deleted original DEM -> {dem_file.name}")
        print(f"Clean Up [Msg 2/2]: Deleting of original DEM will not take place for testing -> {dem_file.name}")
    except OSError as e:
        print(f"Clean Up [ERROR]: Error deleting original DEM -> {dem_file.name}\n   ERROR: {e}")
        return False
    
    return True


def _final_cleanup():
    """
    Cleans up the temporary directory after all processing is complete.
    """
    try:
        if TEMP_DIR.exists():
            shutil.rmtree(TEMP_DIR)
            print(f"INFO: Successfully deleted temp directory:\n   - {TEMP_DIR}\n")
    except OSError as e:
        print(f"WARNING: Could not delete temp directory:\n   - {TEMP_DIR}\n   ERROR: {e}\n")


def _fill_single_dem(dem_path: Path, wbt: whitebox.WhiteboxTools) -> bool:
    """
    Fills depressions in a single DEM file, reapplies mask and deletes original DEM.
     Returns True on success, False on failure.
    """
    # Define the output file name and path
    out_name = dem_path.stem + FILLED_SUF
    out_file = FILLED_DIR / out_name

    # If filled DEM exists, delete original and skip processing.
    existance = _validate_existance(out_file, dem_path)
    if existance is not None:
        return existance

    # Read the original DEM to check if it's all ocean
    print(f"Filling [Msg 1/5]: Creating ocean mask from -> {dem_path.name}")
    profile, orig_arr, ocean_mask = _create_ocean_mask(dem_path)
    if orig_arr is None:
        return False

    # Validate that the DEM is not entirely ocean
    ocean_check = _validate_land(ocean_mask, dem_path)
    if ocean_check is not None:
        return ocean_check
    
    # Create a temporary file for processing
    temp_input_dem = _create_temp_file(dem_path, profile, orig_arr)

    # Fill the depressions in the DEM using WhiteboxTools
    print(f"Filling [Msg 2/5]: Filling DEM -> {dem_path.name}")
    if not _wbt_fill(wbt, temp_input_dem, out_file):
        return False

    # Restore the ocean mask to the filled DEM
    if not _restore_mask(out_file, ocean_mask):
        return False
    
    # After successful filling, clean up.
    return _clean_up(dem_path, temp_input_dem)


def _fill_single_dem_with_padding(dem_path: Path, wbt: whitebox.WhiteboxTools) -> bool:
    """
    Fills depressions on a single DEM tile using a buffer from its neighbors
    to prevent edge artifacts, while correctly handling ocean masking and cleanup.
    Returns True on success, False on failure.
    """
    # Define the final output file path for the core (unpadded) tile
    out_file = FILLED_DIR / (dem_path.stem + FILLED_SUF)

    # If final filled DEM exists, skip processing.
    if _validate_existance(out_file, dem_path):
        return True

    # Read the tile with a 1-cell padding from its neighbors
    print(f"Padding [Msg 1/6]: Reading tile with padding -> {dem_path.name}")
    try:
        # 'profile' and 'transform' here belong to the original, unpadded tile
        padded_dem, transform, profile = read_tile_with_padding(dem_path)
    except FileNotFoundError as e:
        print(f"Padding [ERROR]: Could not read tile for padding: {e}")
        return False

    # Create an ocean mask for the PADDED dem
    print(f"Masking [Msg 2/6]: Creating ocean mask for padded tile")
    padded_profile, masked_padded_dem, ocean_mask_padded = _create_ocean_mask(padded_dem, profile)
    
    # Validate that the padded DEM is not entirely ocean
    if _validate_land(ocean_mask_padded, dem_path):
        return True

    # Create a temporary file for the masked, padded DEM
    temp_padded_input_path = _create_temp_file(dem_path, padded_profile, masked_padded_dem)
    
    # Fill depressions on the temporary padded DEM file
    print(f"Filling [Msg 3/6]: Filling depressions on padded DEM -> {dem_path.name}")
    temp_filled_padded_path = TEMP_DIR / (dem_path.stem + "_filled_padded.tif")
    if not _wbt_fill(wbt, temp_padded_input_path, temp_filled_padded_path):
        # Clean up if filling fails
        temp_padded_input_path.unlink(missing_ok=True)
        return False

    # Read the filled padded result and extract the core
    print(f"Extraction [Msg 4/6]: Extracting core from filled padded tile")
    with rasterio.open(temp_filled_padded_path) as src:
        filled_padded_dem = src.read(1)
    
    # Slice the central portion, discarding the padding
    core_filled_dem = filled_padded_dem[1:-1, 1:-1]

    # Save the final core data using the original tile's profile
    print(f"Saving [Msg 5/6]: Saving final filled core tile -> {out_file.name}")
    with rasterio.open(out_file, 'w', **profile) as dst:
        dst.write(core_filled_dem, 1)

    # After successful filling and saving, clean up all temporary files.
    print(f"Cleanup [Msg 6/6]: Cleaning up temporary files for -> {dem_path.name}")
    return _clean_up(dem_path, temp_padded_input_path, temp_filled_padded_path)


def fill_dems():
    """
    Main function to fill depressions in all DEM files found in the data directory.
    """
    print("\nStarting depression filling process...\n")

    # Initialize WhiteboxTools
    wbt = _init_wbt()
    if wbt is None:
        print("\nEXITING: Failed to initialise WhiteboxTools.\n")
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
    successful_files = 0
    total_files = len(dem_files)

    # Process each DEM file
    try:
        for i, dem_path in enumerate(dem_files):
            print(f"\nINFO: Processing DEM [{i + 1}/{total_files}]: {dem_path.name}")
            # if _fill_single_dem(dem_path, wbt):
            #     successful_files += 1
            if _fill_single_dem_with_padding(dem_path, wbt):
                successful_files += 1

    
    except KeyboardInterrupt:
        print("\n\nEXITING: Process interrupted by user.")

    finally:
        print(f"\n\nDONE: All tasks complete. Successfully processed [{successful_files} / {total_files}] DEMs.")
        print(f"DONE: Filled DEMs saved to:\n   - {FILLED_DIR}")

        print("\nINFO: Deleting temporary directory...")
        _final_cleanup()


if __name__ == "__main__":
    """
    Run the depression filling process.
    """
    fill_dems()
