"""
df_helpers.py
~ Depression Filler Helpers
This file contains helper functions for depression_filler.py.
"""

import whitebox
import rasterio
import shutil
import numpy as np

from scipy import ndimage
from pathlib import Path
from rasterio.windows import Window
from rasterio.transform import from_origin

from utils.paths import TEMP_DIR, TEMP_SUF
from utils.constants import nbr_offsets, INITIAL_PADDING, FINAL_PADDING
from utils.d_utils import read_dem
from .tile_finder import find_next_tile


def _wbt_callback(msg):
    """
    A custom callback function for WhiteboxTools to handle progress messages.
    Limits the output to avoid flooding the console.
    Only has an effect if verbose is set to True in WhiteboxTools initialisation.
    """
    if not "%" in msg:
        print(msg, flush=True)


def init_wbt() -> whitebox.WhiteboxTools | None:
    """
    Initialises WhiteboxTools for processing DEM files.
    """
    try:
        print("Depression Filler [INFO]: Initialising WhiteboxTools for new process...")

        wbt = whitebox.WhiteboxTools()
        wbt.__max_procs = -1
        wbt.verbose = False

        print("Depression Filler [INFO]: WhiteboxTools initialised successfully.")

        return wbt
    
    except ImportError:
        print("Depression Filler [ERROR]: WhiteboxTools is not installed. Please install it using 'pip install -r requirements.txt'.")
        return None
    
    except Exception as e:
        print(f"Depression Filler [ERROR]: An error occurred when initialising Whitebox Tools:\n   ERROR: {e}")
        return None


def check_existence(out_file: Path) -> bool:
    """
    Checks if the output file already exists.
    If it does, it attempts to delete it so it can be recreated, avoiding errors.
    """
    if out_file.exists():
        print(f"Cleaning [Msg 1/2]: Filled DEM already exists -> {out_file.name} ")

        try:
            out_file.unlink()
            print(f"Cleaning [Msg 2/2]: Filled DEM deleted -> {out_file.name}")

        except OSError as e:
            print(f"Cleaning [ERROR]: Error deleting filled DEM -> {out_file.name}:\n   ERROR: {e}")
            return False
        
    return True


def pad_dem(tile_path: Path) -> tuple[np.ndarray, dict, rasterio.Affine, float]:
    """
    Loads a DEM tile and pads it by pulling rows/cols from its 8 neighbors.
    If a neighbor does not exist, it pads with zeros.
    """
    # Set the padding size
    padding = INITIAL_PADDING

    # Read the original DEM tile
    print(f"Padding [Msg 1/4]: Reading original DEM -> {tile_path.name}")
    org_dem, org_nodata, org_transform, org_profile = read_dem(tile_path)

    # Create a padded array with zeros
    print(f"Padding [Msg 2/4]: Padding original DEM by {padding} rows/cols on each side -> {tile_path.name}")
    nrows, ncols = org_dem.shape
    padded_shape = (nrows + (padding * 2), ncols + (padding * 2))
    padded_dem = np.full(padded_shape, org_nodata, dtype=org_dem.dtype)
    padded_dem[padding:-padding, padding:-padding] = org_dem

    print(f"Padding [Msg 3/4]: Finding and reading padding rows/cols from neighbours -> {tile_path.name}")
    for drow, dcol in nbr_offsets:
        nbr_path = find_next_tile(tile_path, (drow, dcol))

        if not (nbr_path and nbr_path.exists()):
            print(f"Padding [WARNING]: No neighbour found for offset ({drow}, {dcol}). Padding with zeros")
            continue

        with rasterio.open(nbr_path) as n_src:
            # Define source window in neighbor based on relative position
            if drow == -1: src_r_slice = slice(n_src.height - padding, n_src.height)  # Top edge of neighbor
            elif drow == 1: src_r_slice = slice(0, padding)  # Bottom edge of neighbor
            else: src_r_slice = slice(0, n_src.height)  # Full height

            if dcol == -1: src_c_slice = slice(n_src.width - padding, n_src.width)  # Left edge of neighbor
            elif dcol == 1: src_c_slice = slice(0, padding)  # Right edge of neighbor
            else: src_c_slice = slice(0, n_src.width)  # Full width

            # Define destination slice in the padded array
            if drow == -1: dest_r_slice = slice(0, padding)  # Top slice of padded array
            elif drow == 1: dest_r_slice = slice(padded_shape[0] - padding, padded_shape[0])  # Bottom slice
            else: dest_r_slice = slice(padding, -padding)  # Middle (vertical)

            if dcol == -1: dest_c_slice = slice(0, padding)  # Left slice of padded array
            elif dcol == 1: dest_c_slice = slice(padded_shape[1] - padding, padded_shape[1])  # Right slice
            else: dest_c_slice = slice(padding, -padding)  # Middle (horizontal)

            # Read data from the source window and place it in the destination slice
            try:
                window = Window.from_slices(rows=src_r_slice, cols=src_c_slice)
                data = n_src.read(1, window=window)
                padded_dem[dest_r_slice, dest_c_slice] = data
            except Exception as e:
                print(f"Padding [ERROR]: Could not read from neighbour {nbr_path.name}. Using zeros.\n   Error: {e}\n")

    # Calculate the new transform for the padded array
    padded_transform = from_origin(
        org_transform.xoff - (padding * org_transform.a),
        org_transform.yoff - (padding * org_transform.e), # transform.e is negative
        org_transform.a,
        org_transform.e
    )

    print(f"Padding [Msg 4/4]: Successfully padded DEM -> {tile_path.name}")

    return padded_dem, org_profile, padded_transform, org_nodata


def save_padded_dem(dem_path: Path, profile: dict, padded_dem: np.ndarray, padded_transform) -> Path | None:
    """
    Creates a temporary file for the padded DEM.
    """
    # Define a path for the temporary file
    padded_dem_path = TEMP_DIR / f"{dem_path.stem}{TEMP_SUF}"
    
    try:
        # Update profile for the padded DEM
        profile.update({
            'height': padded_dem.shape[0],
            'width': padded_dem.shape[1],
            'transform': padded_transform
        })

        # Write the padded DEM to the temporary file
        with rasterio.open(padded_dem_path, 'w', **profile) as dst:
            dst.write(padded_dem, 1)
    
    except Exception as e:
        print(f"Saving [ERROR]: Could not save padded DEM to temporary file -> {padded_dem_path.name}:\n   ERROR: {e}")
        return None

    return padded_dem_path


def apply_mask(dem_path: Path, ocean_mask: np.ndarray) -> bool:
    """
    Appliers the ocean mask to the DEM before it is filled.
    """
    print(f"Masking [Msg 1/2]: Applying ocean mask to DEM -> {dem_path.name}")
    try:
        with rasterio.open(dem_path, 'r+') as dst:
            arr = dst.read(1)
            nodata = dst.nodata

            kernel = np.ones((3, 3), dtype=int)
            land_neighbors = ndimage.convolve(~ocean_mask, kernel, mode='constant', cval=0)
            coastal_ocean = ocean_mask & (land_neighbors > 0)

            arr[ocean_mask & ~coastal_ocean] = nodata
            arr[coastal_ocean] = 0
            dst.write(arr, 1)

        print(f"Masking [Msg 2/2]: Applied ocean mask to DEM -> {dem_path.name}")
        return True

    except Exception as e:
        print(f"Masking [ERROR]: Error restoring mask -> {dem_path.name}\n   ERROR: {e}")
        return False


def wbt_fill(wbt: whitebox.WhiteboxTools, temp_in_dem: Path, temp_out_dem: Path) -> bool:
    """
    Fills depressions in a DEM using WhiteboxTools.
    """
    print(f"Filling [Msg 1/2]: Filling depressions in DEM -> {temp_in_dem.name}")

    try:
        wbt.fill_depressions(
            dem=str(temp_in_dem),
            output=str(temp_out_dem),
            callback=_wbt_callback
        )

        print(f"Filling [Msg 2/2]: Filled DEM and saved file -> {temp_out_dem.name}")
        return True

    except Exception as e:
        print(f"Filling [ERROR]: An error occurred while filling depressions in DEM:\n   ERROR: {e}")
        return False


def crop_dem(temp_out_path: Path) -> tuple[np.ndarray | None, float]:
    """
    Opens the temporary padded, filled DEM file and crops it to the final padding size.
    """
    print(f"Cropping [Msg 1/2]: Cropping filled padded DEM -> {temp_out_path.name}")

    pixels_to_crop = INITIAL_PADDING - FINAL_PADDING
    
    with rasterio.open(temp_out_path) as src:
        filled_padded_dem = src.read(1)
        nodata = src.nodata

        org_rows, org_cols = filled_padded_dem.shape
        print(f"Cropping [DEBUG]: Padded filled DEM shape: ({org_rows} x {org_cols})")

        # Ensure the number of rows/cols to crop is valid
        if pixels_to_crop < 0:
            print(f"Cropping [ERROR]: Crop value is less than 0, cannot crop less than 0 rows/cols -> {temp_out_path.name}")
            return None, nodata

        # Crop the filled padded DEM
        if pixels_to_crop > 0:
            cropped_dem = filled_padded_dem[pixels_to_crop:-pixels_to_crop, pixels_to_crop:-pixels_to_crop]
        else:
            cropped_dem = filled_padded_dem

        # Validate the cropped array
        if cropped_dem.size == 0:
            print(f"Cropping [ERROR]: Cropping resulted in an empty array (0x0) -> {temp_out_path.name}")
            return None, nodata
        
        print(f"Cropping [Msg 2/2]: Successfully cropped filled padded DEM -> {temp_out_path.name}")

        new_rows, new_cols = cropped_dem.shape
        print(f"Cropping [DEBUG]: Cropped filled DEM shape: ({new_rows} x {new_cols})")

        return cropped_dem, nodata


def save_dem(cropped_dem: np.ndarray, out_path: Path, org_profile: dict, nodata: float) -> bool:
    """
    Saves a cropped DEM array to a final output file with updated metadata.
    """
    print(f"Saving [Msg 1/2]: Saving final DEM -> {out_path.name}")
    try:
        # Update profile for the final cropped DEM
        final_profile = org_profile.copy()
        final_transform = from_origin(
            org_profile['transform'].xoff - (FINAL_PADDING * org_profile['transform'].a),
            org_profile['transform'].yoff - (FINAL_PADDING * org_profile['transform'].e),
            org_profile['transform'].a,
            org_profile['transform'].e
        )
        final_profile.update({
            'height': cropped_dem.shape[0],
            'width': cropped_dem.shape[1],
            'transform': final_transform,
            'nodata': nodata
        })

        with rasterio.open(out_path, 'w', **final_profile) as dst:
            dst.write(cropped_dem, 1)
        
        print(f"Saving [Msg 2/2]: Successfully saved final filled DEM -> {out_path.name}")
        return True

    except Exception as e:
        print(f"Saving [ERROR]: Error during final saving -> {out_path.name}\n   ERROR: {e}")
        return False


def clean_up(dem_file: Path | None, temp_files: list, delete_org: bool = False):
    """
    Deletes the temporary files created during the depression filling process.
    Also deletes the original DEM file if specified.
    """
    # The number of files to delete, therefore the number of messages to print
    msg_count = len(temp_files)
    if delete_org and dem_file is not None:
        msg_count += 1

    for i, temp_file in enumerate(temp_files):
        print(f"Cleaning [DEBUG]: {temp_file.name}")
    
    # Delete temporary files
    for i, temp_file in enumerate(temp_files):
        try:
            temp_file.unlink()
            print(f"Cleaning [Msg {i+1}/{msg_count}]: Deleted temporary DEM -> {temp_file.name}")

        except OSError as e:
            print(f"WARNING: Failed to delete temporary DEM -> {temp_file.name}")
            continue
    
    # Delete the original DEM if specified
    if delete_org:
        if dem_file is not None and dem_file.exists():
            try:
                dem_file.unlink()
                print(f"Cleaning [Msg {msg_count}/{msg_count}]: Deleted original DEM -> {dem_file.name}")
        
            except OSError as e:
                print(f"WARNING: Failed to delete original DEM -> {dem_file.name}\n   ERROR: {e}")


def final_cleanup():
    """
    Deletes the temporary directory and any temporary files within it after all processing is complete.
    """
    print("\nCleaning [Msg 1/2]: Deleting temporary directory and contents...")
    try:
        if TEMP_DIR.exists():
            shutil.rmtree(TEMP_DIR)
            print(f"Cleaning [Msg 2/2]: Successfully deleted temporary directory:\n   - {TEMP_DIR}\n")
    except OSError as e:
        print(f"WARNING: Could not delete temp directory:\n   - {TEMP_DIR}\n   ERROR: {e}\n")
