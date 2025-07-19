import shutil
import whitebox
import rasterio
import numpy as np

from pathlib import Path
from rasterio.windows import Window
from rasterio.transform import from_origin
from scipy import ndimage

from utils.paths import FILLED_SUF, FILLED_DIR, DATA_DIR, TEMP_DIR, TEMP_SUF
from utils.constants import nbr_offsets, INITIAL_PADDING, FINAL_PADDING
from utils.d_utils import read_dem
from .dp_utils import read_padded_dem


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
        # print(f"Skipping [Msg 1/2]: Filled DEM already exists -> {out_file.name} ")
        print(f"Skipping [Msg]: Filled DEM already existed, deleted for testing -> {out_file.name}")
        return None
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


def _create_ocean_mask(dem_array: np.ndarray, nodata: float):
    """
    Creates a mask for ocean areas (nodata or zero elevation).
    """
    if nodata is None:
        return np.zeros(dem_array.shape, dtype=bool)
    
    ocean_mask = (dem_array == nodata) | (dem_array == 0)
    dem_array[ocean_mask] = nodata
    return ocean_mask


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


def _create_temp_file(dem_path: Path, profile: dict, padded_dem: np.ndarray, padded_transform) -> Path:
    """
    Creates a temporary file for processing the DEM.
    """
    # Define a path for the temporary file
    temp_input_dem = TEMP_DIR / (dem_path.stem + TEMP_SUF)

    # Update profile for the padded DEM
    profile.update({
        'height': padded_dem.shape[0],
        'width': padded_dem.shape[1],
        'transform': padded_transform
    })

    with rasterio.open(temp_input_dem, 'w', **profile) as dst:
        dst.write(padded_dem, 1)

    return temp_input_dem


def _wbt_fill(wbt: whitebox.WhiteboxTools, temp_in_dem: Path, temp_out_dem: Path) -> bool:
    """
    Fills depressions in the DEM using WhiteboxTools.
    """
    try:
        wbt.fill_depressions(
            dem=str(temp_in_dem),
            output=str(temp_out_dem),
            callback=_wbt_callback
        )

        print(f"Filling [Msg 3/5]: Filled DEM and saved file -> {temp_out_dem.name}")
        return True
    
    except whitebox.WhiteboxToolError as e:
        print(f"Filling [ERROR]: Error filling DEM -> {temp_in_dem.name}\n   ERROR: {e}")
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


def _clean_up(dem_file: Path, temp_files: list) -> bool:
    """
    Cleans up temporary files and original DEM after processing.
    """
    msg_count = len(temp_files)
    if dem_file is not None:
        msg_count += 1
    
    for i, temp_file in enumerate(temp_files):
        try:
            temp_file.unlink()
            print(f"Cleaning [Msg {i+1}/{msg_count}]: Deleted temporary DEM -> {temp_file.name}")
        except OSError as e:
            print(f"Cleaning [ERROR]: Error deleting tempory DEM -> {temp_file.name}\n   ERROR: {e}")
            return False
    
    if dem_file is None:
        try:
            # dem_file.unlink()
            # print(f"Clean Up [Msg {msg_count}/{msg_count}]: Deleted original DEM -> {dem_file.name}")
            print(f"Cleaning [Msg {msg_count}/{msg_count}]: Deleting of original DEM will not take place for testing -> {dem_file.name}")
        except OSError as e:
            print(f"Cleaning [ERROR]: Error deleting original DEM -> {dem_file.name}\n   ERROR: {e}")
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


# ------------------------------------------------------------------------------------------------------------------------

def _process_and_save_filled_dem(temp_out_file: Path, final_out_file: Path, ocean_mask: np.ndarray, 
                                original_profile: dict, initial_padding: int, final_padding: int):
    """
    Opens the filled DEM, restores the ocean mask, crops it to the final padding size, and saves the result.
    """
    print(f"Processing: Restoring ocean mask and cropping filled DEM -> {final_out_file.name}")
    try:
        with rasterio.open(temp_out_file) as src:
            filled_padded_dem = src.read(1)
            nodata = src.nodata

            # Restore the ocean mask on the filled, padded DEM
            filled_padded_dem[ocean_mask] = nodata
            
            # Crop the filled DEM to the final padding size
            pixels_to_crop = initial_padding - final_padding
            if pixels_to_crop < 0:
                print("ERROR: final_padding cannot be greater than initial_padding.")
                return False

            if pixels_to_crop > 0:
                cropped_dem = filled_padded_dem[pixels_to_crop:-pixels_to_crop, pixels_to_crop:-pixels_to_crop]
            else:
                cropped_dem = filled_padded_dem

            if cropped_dem.size == 0:
                print(f"Processing [ERROR]: Cropping resulted in an empty array (0x0).")
                print(f"  - Padded DEM shape: {filled_padded_dem.shape}")
                print(f"  - Pixels to crop per side: {pixels_to_crop}")
                return False

            # Update profile for the final cropped DEM
            final_profile = original_profile.copy()
            final_transform = from_origin(
                original_profile['transform'].xoff - (final_padding * original_profile['transform'].a),
                original_profile['transform'].yoff - (final_padding * original_profile['transform'].e),
                original_profile['transform'].a,
                original_profile['transform'].e
            )
            final_profile.update({
                'height': cropped_dem.shape[0],
                'width': cropped_dem.shape[1],
                'transform': final_transform,
                'nodata': nodata
            })

            with rasterio.open(final_out_file, 'w', **final_profile) as dst:
                dst.write(cropped_dem, 1)
        
        print(f"Processing: Saved final filled DEM -> {final_out_file.name}")
        return True

    except Exception as e:
        print(f"Processing [ERROR]: Error during final processing and saving -> {final_out_file.name}\n   ERROR: {e}")
        return False

# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

def _fill_single_dem(dem_path: Path, wbt: whitebox.WhiteboxTools) -> bool:
    """
    Fills depressions in a single DEM file using padding from neighbors.
    """
    # Define the output file name and path
    out_name = dem_path.stem + FILLED_SUF
    out_file = FILLED_DIR / out_name

    # If filled DEM exists, delete original and skip processing.
    existance = _validate_existance(out_file, dem_path)
    if existance is not None:
        return existance


    # Read DEM with padding
    try:
        padded_dem, orig_profile, padded_transform, nodata = read_padded_dem(dem_path, INITIAL_PADDING)
        orig_profile['nodata'] = nodata
    except FileNotFoundError as e:
        print(f"ERROR: Could not read DEM {dem_path.name}. Skipping. \n   ERROR: {e}")
        return False
    except Exception as e:
        print(f"ERROR: Failed during padding for {dem_path.name}. Skipping. \n   ERROR: {e}")
        return False


    # Create ocean mask and validate
    
    # Read the original DEM to check if it's all ocean
    print(f"Filling [Msg 1/5]: Creating ocean mask from -> {dem_path.name}")
    ocean_mask = _create_ocean_mask(padded_dem, nodata)

    # Validate that the DEM is not entirely ocean
    ocean_check = _validate_land(ocean_mask, dem_path)
    if ocean_check is not None:
        return ocean_check
    

    # Create temporary file for WBT input

    # Create a temporary file for processing
    temp_in_dem = _create_temp_file(dem_path, orig_profile, padded_dem, padded_transform)
    temp_out_dem = TEMP_DIR / (dem_path.stem + "_filled_temp.tif")

    # Fill the depressions in the DEM using WhiteboxTools
    print(f"Filling [Msg 2/5]: Filling DEM -> {temp_in_dem.name}")
    if not _wbt_fill(wbt, temp_in_dem, temp_out_dem):
        return False
    # print(f"Filling [Msg 3/5]: Filled DEM saved to temporary file -> {temp_filled_dem.name}")

    # Restore mask, crop, and save final output

    # Restore the ocean mask to the filled DEM
    # if not _restore_mask(out_file, ocean_mask):
    #     return False

    print(f"Filling [Msg 4/5]: Cropping filled DEM and restoring mask...")
    if not _process_and_save_filled_dem(temp_out_dem, out_file, ocean_mask, orig_profile, INITIAL_PADDING, FINAL_PADDING):
        _clean_up(None, [temp_in_dem, temp_out_dem])
        return False
    print(f"Filling [Msg 5/5]: Successfully created final filled DEM -> {out_file.name}")
    
    # After successful filling, clean up.
    return _clean_up(dem_path, [temp_in_dem, temp_out_dem])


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
    successful_files, total_files = 0, len(dem_files)

    # Process each DEM file
    try:
        for i, dem_path in enumerate(dem_files):
            print(f"\nINFO: Processing DEM [{i+1}/{total_files}]: {dem_path.name}")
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
    Run the depression filling process.
    """
    fill_dems()
