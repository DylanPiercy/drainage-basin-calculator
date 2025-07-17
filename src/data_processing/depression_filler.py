import shutil
import whitebox
import rasterio
import numpy as np

from pathlib import Path
from scipy import ndimage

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


def _create_ocean_mask(dem_path: Path):
    """
    Reads a DEM file and creates a mask for ocean areas.
    """
    try:
        with rasterio.open(dem_path) as src:
            profile = src.profile
            orig_arr = src.read(1)
            orig_nodata = src.nodata
            
            if orig_nodata is None:
                return profile, orig_arr, np.zeros(orig_arr.shape, dtype=bool)

    except rasterio.errors.RasterioIOError as e:
        print(f"Rasterio [ERROR]: Could not read {dem_path.name}:\n   ERROR: {e}")
        return None, None, None
    
    # Create the ocean mask
    ocean_mask = (orig_arr == orig_nodata)
    orig_arr[ocean_mask] = orig_nodata

    return profile, orig_arr, ocean_mask

    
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
def _clean_up(temp_file: Path, dem_file: Path) -> bool:
    """
    Cleans up temporary files and original DEM after processing.
    """
    try:
        temp_file.unlink()
        print(f"Clean Up [Msg 1/2]: Deleted temporary DEM -> {temp_file.name}")
    except OSError as e:
        print(f"Clean Up [ERROR]: Error deleting tempory DEM -> {temp_file.name}\n   ERROR: {e}")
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
    return _clean_up(temp_input_dem, dem_path)


def fill_dems():
    """
    Main function to fill depressions in all DEM files found in the data directory.
    """
    print("\nStarting depression filling process...\n")

    # Initialize WhiteboxTools
    wbt = _init_wbt()
    if wbt is None:
        print("EXITING: Failed to initialise WhiteboxTools.")
        return

    # Ensure necessary directories exist
    FILLED_DIR.mkdir(exist_ok=True)
    TEMP_DIR.mkdir(exist_ok=True)

    # Find all DEM files in the data directory
    dem_files = list(DATA_DIR.glob("*.tif"))
    if not dem_files:
        print(f"EXITING: No DEM files found in:\n   - {DATA_DIR}")
        return

    print(f"STARTING: Found {len(dem_files)} DEM files requiring processing in:\n   - {DATA_DIR}\n")

    # Initialise counters
    successful_files = 0
    total_files = len(dem_files)

    # Process each DEM file
    try:
        for i, dem_path in enumerate(dem_files):
            print(f"\nINFO: Processing DEM [{i + 1}/{total_files}]: {dem_path.name}")
            if _fill_single_dem(dem_path, wbt):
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
    Run the depression filling process for all DEM files in parallel.
    """
    fill_dems()
