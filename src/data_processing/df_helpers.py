"""
df_helpers.py
~ Depression Filler Helpers
This module contains helper functions for depression_filler.py.
"""

import whitebox
import rasterio
import shutil
import numpy as np

from pathlib import Path
from rasterio.windows import Window
from rasterio.transform import from_origin

from utils.paths import TEMP_DIR, TEMP_SUF
from utils.constants import nbr_offsets, FILL_PADDING, OCEAN_THRESHOLD
from .tile_finder import find_next_tile
import scipy.ndimage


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
    padding = FILL_PADDING

    # Read the original DEM tile
    print(f"Padding [Msg 1/4]: Reading original DEM -> {tile_path.name}")

    with rasterio.open(tile_path) as src:
        org_dem = src.read(1, masked=True)
        org_nodata = src.nodata
        org_transform = src.transform
        org_profile = src.profile.copy()
    src.close()

    # Create a padded array with zeros
    print(f"Padding [Msg 2/4]: Padding by {padding} rows/cols on each side of -> {tile_path.name}")
    nrows, ncols = org_dem.shape
    padded_shape = (nrows + (padding * 2), ncols + (padding * 2))
    padded_dem = np.full(padded_shape, org_nodata, dtype=org_dem.dtype)
    padded_dem[padding:-padding, padding:-padding] = org_dem

    print(f"Padding [Msg 3/4]: Finding and reading padding rows/cols from neighbours of -> {tile_path.name}")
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
                data = n_src.read(1, window=window, masked=True)
                padded_dem[dest_r_slice, dest_c_slice] = data
            except Exception as e:
                print(f"Padding [ERROR]: Could not read from neighbour {nbr_path.name}. Using zeros.\n   Error: {e}\n")

    # Apply the transformation to the padded DEM
    xres = org_transform.a
    yres = abs(org_transform.e)

    # This correction is needed to ensure that the padded DEM is correctly aligned with the original DEM.
    # This is not a perfect solution and should be improved in the future.
    yres_correction_shift = 0.003

    xoff = org_transform.xoff - (padding * xres)
    yoff = org_transform.yoff + (padding * yres) - yres_correction_shift

    # from_origin expects positive xsize, ysize
    padded_transform = from_origin(
        xoff,
        yoff,
        xres,
        yres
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


def correct_mask(dem_path: Path) -> bool:
    """
    Applies the ocean mask to the DEM before it is filled.
    For each contiguous region of zeros, performs a flood fill. Only if the size of the filled region is greater than OCEAN_THRESHOLD will it be marked as nodata.
    """
    print(f"Masking [Msg 1/2]: Applying ocean mask to DEM -> {dem_path.name}")
    try:
        with rasterio.open(dem_path, 'r+') as dst:
            arr = dst.read(1)
            nodata = dst.nodata

            # Find all contiguous regions of zeros
            zero_mask = (arr == 0)
            structure = np.ones((3, 3), dtype=bool)  # 8-connectivity
            labeled, num_features = scipy.ndimage.label(zero_mask, structure=structure) # type: ignore

            for region_label in range(1, int(num_features) + 1):
                region = (labeled == region_label)
                region_size = np.sum(region)
                if region_size > OCEAN_THRESHOLD:
                    arr[region] = nodata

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


def crop_dem(dem_path: Path) -> bool:
    """
    Opens the filled padded DEM and crops it to remove the padding.
    """
    print(f"Cropping [Msg 1/2]: Cropping filled padded DEM -> {dem_path.name}")

    # Check if the file exists
    if not dem_path.exists():
        print(f"Cropping [ERROR]: Filled padded DEM does not exist -> {dem_path.name}")
        return False

    # Calculate the number of pixels to crop
    pixels_to_crop = FILL_PADDING

    # Check the number of pixels to crop is valid
    if pixels_to_crop < 0:
        print(f"Cropping [ERROR]: pixels_to_crop < 0 ({pixels_to_crop}) -> {dem_path.name}")
        return False
    
    # Open the filled padded DEM and crop it
    with rasterio.open(dem_path) as src:
        nodata = src.nodata
        profile = src.profile.copy()
        orig_width = src.width
        orig_height = src.height

        win = Window(
            col_off=pixels_to_crop,                 # type: ignore
            row_off=pixels_to_crop,                 # type: ignore
            width=orig_width - 2 * pixels_to_crop,  # type: ignore
            height=orig_height - 2 * pixels_to_crop,# type: ignore
        )

        cropped_dem = src.read(1, window=win, masked=True)
        new_transform = src.window_transform(win)

        org_rows, org_cols = src.read(1, masked=True).shape
        print(f"Cropping [DEBUG]: Padded filled DEM shape: ({org_rows} x {org_cols})")

    # Validate the cropped array
    if cropped_dem.size == 0:
        print(f"Cropping [ERROR]: Cropping resulted in an empty array (0x0) -> {dem_path.name}")
        return False
    
    # Update the profile for the cropped DEM
    new_height, new_width = cropped_dem.shape
    profile.update({
        'height': new_height,
        'width': new_width,
        'transform': new_transform,
        'nodata': nodata
    })

    # Write the cropped DEM to the original file path
    with rasterio.open(dem_path, 'w', **profile) as dst:
        dst.write(cropped_dem, 1)

    print(f"Cropping [Msg 2/2]: Successfully cropped filled padded DEM -> {dem_path.name}")

    print(f"Cropping [DEBUG]: Cropped filled DEM shape: ({new_height} x {new_width})")

    return True


def clean_up(dem_file: Path | None, temp_files: list, delete_org: bool = False):
    """
    Deletes the temporary files created during the depression filling process.
    Also deletes the original DEM file if specified.
    """
    # The number of files to delete, therefore the number of messages to print
    msg_count = len(temp_files)
    if delete_org and dem_file is not None:
        msg_count += 1
    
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
