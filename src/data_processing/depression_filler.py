import shutil
import whitebox
import rasterio
import numpy as np

from pathlib import Path
from rasterio.windows import Window
from rasterio.transform import from_origin

from utils.paths import FILLED_SUF, FILLED_DIR, DATA_DIR, TEMP_DIR, TEMP_SUF
from utils.constants import INITIAL_PADDING, FINAL_PADDING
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


def _validate_existance(out_file: Path) -> bool:
    """
    Validates if the filled DEM already exists.
    """
    if out_file.exists():
        print(f"Skipping: Filled DEM already exists -> {out_file.name}")
        return True
    return False


def _create_ocean_mask(dem_array: np.ndarray, nodata: float):
    """
    Creates a mask for ocean areas (nodata or zero elevation).
    This function now modifies the array in place.
    """
    if nodata is None:
        # If no nodata value, there's nothing to mask.
        return
    
    # Identify cells that are nodata or at/below sea level.
    ocean_mask = (dem_array == nodata) | (dem_array <= 0)
    # Set these cells to the nodata value before filling.
    dem_array[ocean_mask] = nodata


def _validate_land(dem_array: np.ndarray, nodata: float, dem_path: Path) -> bool:
    """
    Validates if the DEM is entirely ocean.
    """
    if np.all(dem_array == nodata):
        print(f"Skipping: Padded DEM for {dem_path.name} is 100% ocean or invalid data.")
        return True
    return False


def _create_temp_file(dem_path: Path, profile: dict, padded_dem: np.ndarray, padded_transform) -> Path:
    """
    Creates a temporary file for the padded DEM to be used by WhiteboxTools.
    """
    temp_input_dem = TEMP_DIR / (dem_path.stem + TEMP_SUF)
    
    profile.update({
        'height': padded_dem.shape[0],
        'width': padded_dem.shape[1],
        'transform': padded_transform
    })

    with rasterio.open(temp_input_dem, 'w', **profile) as dst:
        dst.write(padded_dem, 1)

    return temp_input_dem


def _wbt_fill(wbt: whitebox.WhiteboxTools, temp_input_dem: Path, temp_out_file: Path) -> bool:
    """
    Fills depressions in the DEM using WhiteboxTools.
    """
    try:
        wbt.fill_depressions(
            dem=str(temp_input_dem),
            output=str(temp_out_file),
            callback=_wbt_callback
        )
        return True
    except whitebox.WhiteboxToolError as e:
        print(f"Filling [ERROR]: Error filling DEM -> {temp_input_dem.name}\n   ERROR: {e}")
        return False


def _crop_and_save_final_dem(temp_out_file: Path, final_out_file: Path, original_profile: dict):
    """
    Opens the filled DEM, crops it to the final padding size, and saves the result.
    This version no longer reapplies the ocean mask.
    """
    print(f"Processing: Cropping filled DEM -> {final_out_file.name}")
    try:
        with rasterio.open(temp_out_file) as src:
            filled_padded_dem = src.read(1)
            nodata = src.nodata
            
            # Crop the filled DEM to the final padding size
            pixels_to_crop = INITIAL_PADDING - FINAL_PADDING
            if pixels_to_crop < 0:
                raise ValueError("FINAL_PADDING cannot be greater than INITIAL_PADDING.")

            if pixels_to_crop > 0:
                cropped_dem = filled_padded_dem[pixels_to_crop:-pixels_to_crop, pixels_to_crop:-pixels_to_crop]
            else:
                cropped_dem = filled_padded_dem

            if cropped_dem.size == 0:
                raise ValueError("Cropping resulted in an empty array (0x0).")

            # Update profile for the final cropped DEM
            final_profile = original_profile.copy()
            final_transform = from_origin(
                original_profile['transform'].xoff - (FINAL_PADDING * original_profile['transform'].a),
                original_profile['transform'].yoff - (FINAL_PADDING * original_profile['transform'].e),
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


def _clean_up(temp_files: list):
    """
    Cleans up all temporary files.
    """
    for f in temp_files:
        try:
            if f.exists():
                f.unlink()
        except OSError as e:
            print(f"Clean Up [ERROR]: Error deleting temp file -> {f.name}\n   ERROR: {e}")


def _fill_single_dem(dem_path: Path, wbt: whitebox.WhiteboxTools) -> bool:
    """
    Fills depressions in a single DEM file using padding from neighbors.
    """
    out_name = dem_path.stem + FILLED_SUF
    out_file = FILLED_DIR / out_name

    if _validate_existance(out_file):
        return True

    # --- Step 1: Read DEM with padding ---
    try:
        padded_dem, orig_profile, padded_transform, nodata = read_padded_dem(dem_path, INITIAL_PADDING)
        orig_profile['nodata'] = nodata
    except Exception as e:
        print(f"ERROR: Failed during padding for {dem_path.name}. Skipping. \n   ERROR: {e}")
        return False

    # --- Step 2: Create ocean mask IN-PLACE and validate ---
    print(f"Filling: Creating ocean mask and setting ocean to nodata...")
    _create_ocean_mask(padded_dem, nodata)
    if _validate_land(padded_dem, nodata, dem_path):
        return True

    # --- Step 3: Create temporary file for WBT input ---
    temp_input_dem = _create_temp_file(dem_path, orig_profile, padded_dem, padded_transform)
    temp_filled_dem = TEMP_DIR / (dem_path.stem + "_filled_temp.tif")
    
    # --- Step 4: Fill depressions using WhiteboxTools ---
    print(f"Filling: Calling WhiteboxTools to fill depressions for {temp_input_dem.name}...")
    if not _wbt_fill(wbt, temp_input_dem, temp_filled_dem):
        _clean_up([temp_input_dem, temp_filled_dem])
        return False
    print(f"Filling: WhiteboxTools finished. Temporary filled file created -> {temp_filled_dem.name}")

    # --- Step 5: Crop and save final output ---
    if not _crop_and_save_final_dem(temp_filled_dem, out_file, orig_profile):
        _clean_up([temp_input_dem, temp_filled_dem])
        return False
    print(f"Filling: Successfully created final filled DEM -> {out_file.name}")

    _clean_up([temp_input_dem, temp_filled_dem])
    return True


def fill_dems():
    """
    Main function to fill depressions in all DEM files found in the data directory.
    """
    print("\nStarting depression filling process...\n")
    wbt = _init_wbt()
    if wbt is None:
        print("\nEXITING: Failed to initialise WhiteboxTools.\n")
        return

    FILLED_DIR.mkdir(exist_ok=True)
    TEMP_DIR.mkdir(exist_ok=True)
    dem_files = sorted(list(DATA_DIR.glob("*.tif")))
    if not dem_files:
        print(f"\nEXITING: No DEM files found in:\n   - {DATA_DIR}\n")
        return

    print(f"STARTING: Found {len(dem_files)} DEM files to process in:\n   - {DATA_DIR}\n")
    successful_files = 0
    try:
        for i, dem_path in enumerate(dem_files):
            print(f"\nINFO: Processing DEM [{i + 1}/{len(dem_files)}]: {dem_path.name}")
            if _fill_single_dem(dem_path, wbt):
                successful_files += 1
    except KeyboardInterrupt:
        print("\n\nEXITING: Process interrupted by user.")
    finally:
        print(f"\n\nDONE: All tasks complete. Successfully processed [{successful_files} / {len(dem_files)}] DEMs.")
        print(f"DONE: Filled DEMs saved to:\n   - {FILLED_DIR}")
        if TEMP_DIR.exists():
            print("\nINFO: Cleaning up temporary directory...")
            shutil.rmtree(TEMP_DIR, ignore_errors=True)
            print("INFO: Temporary directory deleted.\n")

if __name__ == "__main__":
    fill_dems()
