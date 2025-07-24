"""
df_helpers.py
~ Depression Filler Helpers
This module contains helper functions for depression_filler.py.
"""
import whitebox
import rasterio
import shutil
import scipy.ndimage
import numpy as np

from pathlib import Path
from rasterio.windows import Window
from rasterio.transform import from_origin

from utils.paths import TEMP_DIR, TEMP_SUF
from utils.constants import nbr_offsets, FILL_PADDING, OCEAN_THRESHOLD
from .tile_finder import find_next_tile


def _wbt_callback(msg: str):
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
        print("[Depression Filler]: Initialising WhiteboxTools...")

        wbt = whitebox.WhiteboxTools()
        wbt.__max_procs = -1
        wbt.verbose = False

        print("[Depression Filler]: WhiteboxTools initialised")

        return wbt
    
    except ImportError:
        print("[Depression Filler]: ERROR - WhiteboxTools is not installed. Please install it using 'pip install -r requirements.txt'.")
        return None
    
    except Exception as e:
        print(f"[Depression Filler]: ERROR - An error occurred when initialising Whitebox Tools:\n   ERROR: {e}")
        return None


def check_existence(out_file: Path) -> bool:
    """
    Checks if the output file already exists.
    If it does, it attempts to delete it so it can be recreated, avoiding errors.
    """
    if out_file.exists():
        print(f"[Depression Filler]: Filled DEM already exists -> {out_file.name} ")

        try:
            out_file.unlink()
            print(f"[Depression Filler]: Filled DEM deleted -> {out_file.name}")

        except OSError as e:
            print(f"[Depression Filler]: WARNING - Failed to delete already existing filled DEM -> {out_file.name}:\n   ERROR: {e}")
            return False
        
    return True


def pad_dem(tile_path: Path, pad_long: bool) -> tuple[np.ndarray, dict, rasterio.Affine]:
    """
    Loads a DEM tile and pads it by pulling rows/cols from its 8 neighbours.
    If a neighbour does not exist, it pads with zeros.
    If pad_long is enabled, the DEM is padded for longitude only.
    """
    # Set the padding size
    padding = FILL_PADDING

    # If pad_long=True, no north/south padding
    pad_row = 0 if pad_long else padding
    pad_col = padding

    # Read the original DEM tile
    with rasterio.open(tile_path) as src:
        org_dem = src.read(1, masked=True)
        org_nodata = src.nodata
        org_transform = src.transform
        org_profile = src.profile.copy()

    # Create a padded array with zeros
    nrows, ncols = org_dem.shape
    padded_shape = (nrows + (pad_row * 2), ncols + (pad_col * 2))
    padded_dem = np.full(padded_shape, org_nodata, dtype=org_dem.dtype)

    # Place the original DEM into its central window
    row_start = pad_row
    row_end   = pad_row + nrows
    col_start = pad_col
    col_end   = pad_col + ncols
    padded_dem[row_start:row_end, col_start:col_end] = org_dem

    print(f"[Depression Filler]: Padding by ({pad_row} rows, {pad_col} cols) for -> {tile_path.name}")

    for drow, dcol in nbr_offsets:
        # Skip north/south neighbours if pad_row == 0
        if pad_row == 0 and drow != 0:
            continue

        # Find the neighbour tile path
        nbr_path = find_next_tile(tile_path, (drow, dcol))

        # Skip if neighbour does not exist
        if not (nbr_path and nbr_path.exists()):
            continue

        with rasterio.open(nbr_path) as n_src:
            # Define source-window slices
            if drow == -1:
                src_r = slice(n_src.height - pad_row, n_src.height)
            elif drow == 1:
                src_r = slice(0, pad_row)
            else:
                src_r = slice(0, n_src.height)

            if dcol == -1:
                src_c = slice(n_src.width - pad_col, n_src.width)
            elif dcol == 1:
                src_c = slice(0, pad_col)
            else:
                src_c = slice(0, n_src.width)

            # Define destination-window slices
            if drow == -1:
                dst_r = slice(0, pad_row)
            elif drow == 1:
                dst_r = slice(padded_shape[0] - pad_row, padded_shape[0])
            else:
                dst_r = slice(row_start, row_end)

            if dcol == -1:
                dst_c = slice(0, pad_col)
            elif dcol == 1:
                dst_c = slice(padded_shape[1] - pad_col, padded_shape[1])
            else:
                dst_c = slice(col_start, col_end)

            # Copy the (masked) data from the source window to the destination slice
            try:
                window = Window.from_slices(rows=src_r, cols=src_c)
                data = n_src.read(1, window=window, masked=True)
                padded_dem[dst_r, dst_c] = data
            except Exception as e:
                print(f"[Depression Filler]: ERROR - Using zeros, failed to read neighbour DEM -> {nbr_path.name}\n   ERROR: {e}")

    # Recompute transform: shift by pad_col columns and pad_row rows
    xres = org_transform.a
    yres = abs(org_transform.e)

    # This correction is needed to ensure that the padded DEM is correctly aligned with the original DEM.
    # This is not a perfect solution and should be revised in the future.
    yres_correction_shift = 0.003

    xoff = org_transform.xoff - (col_start * xres)
    yoff = org_transform.yoff + (row_start * yres) - yres_correction_shift

    padded_transform = from_origin(xoff, yoff, xres, yres)

    print(f"[Depression Filler]: Successfully padded DEM -> {tile_path.name}")

    return padded_dem, org_profile, padded_transform


def save_padded_dem(dem_path: Path, profile: dict, padded_dem: np.ndarray, padded_transform) -> Path | None:
    """
    Saves the padded DEM to a temporary file.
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
        print(f"[Depression Filler]: ERROR - Could not save padded DEM to temporary file -> {padded_dem_path.name}:\n   ERROR: {e}")
        return None

    return padded_dem_path


def correct_mask(dem_path: Path) -> bool:
    """
    Applies the ocean mask to the DEM before it is filled.
    For each contiguous region of zeros, performs a flood fill. Only if the size of the filled region is greater than OCEAN_THRESHOLD will it be marked as nodata.
    """
    print(f"[Depression Filler]: Applying ocean mask to DEM -> {dem_path.name}")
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

        print(f"[Depression Filler]: Applied ocean mask to DEM -> {dem_path.name}")
        return True

    except Exception as e:
        print(f"[Depression Filler]: ERROR - Failed to apply ocean mask to DEM -> {dem_path.name}\n   ERROR: {e}")
        return False


def wbt_fill(wbt: whitebox.WhiteboxTools, temp_in_dem: Path, temp_out_dem: Path) -> bool:
    """
    Fills depressions in a DEM using WhiteboxTools.
    """
    print(f"[Depression Filler]: Filling depressions in DEM -> {temp_in_dem.name}")

    try:
        wbt.fill_depressions(
            dem=str(temp_in_dem),
            output=str(temp_out_dem),
            callback=_wbt_callback
        )

        print(f"[Depression Filler]: Filled DEM and saved file -> {temp_out_dem.name}")
        return True

    except Exception as e:
        print(f"[Depression Filler]: ERROR - An unexpected error occurred while filling depressions in DEM:\n   ERROR: {e}")
        return False


def crop_dem(dem_path: Path, crop_long: bool) -> bool:
    """
    Opens the filled padded DEM and crops it to remove the padding.
    If crop_long is enabled, the DEM is cropped for longitude only.
    """
    print(f"[Depression Filler]: Cropping filled padded DEM -> {dem_path.name}")

    # Check if the file exists
    if not dem_path.exists():
        print(f"[Depression Filler]: ERROR - Filled padded DEM does not exist to crop -> {dem_path.name}")
        return False

    # Set the number of pixels to crop
    pixels_to_crop = FILL_PADDING

    crop_rows = 0 if crop_long else pixels_to_crop
    crop_cols = pixels_to_crop

    # Check the number of pixels to crop is valid
    if pixels_to_crop < 0:
        print(f"[Depression Filler]: ERROR - Number of pixels to crop is < 0 ({pixels_to_crop}) -> {dem_path.name}")
        return False
    
    # Open the filled padded DEM and crop it
    with rasterio.open(dem_path) as src:
        nodata = src.nodata
        profile = src.profile.copy()
        orig_width = src.width
        orig_height = src.height

        win = Window(
            col_off = crop_cols,                   # type: ignore
            row_off = crop_rows,                   # type: ignore
            width   = orig_width - 2 * crop_cols,  # type: ignore
            height  = orig_height - 2 * crop_rows, # type: ignore
        )

        cropped_dem = src.read(1, window=win, masked=True)
        new_transform = src.window_transform(win)

    # Validate the cropped array
    if cropped_dem.size == 0:
        print(f"[Depression Filler]: ERROR - Cropping resulted in an empty array (0x0) -> {dem_path.name}")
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

    print(f"[Depression Filler]: Successfully cropped filled padded DEM -> {dem_path.name}")

    return True


def clean_up(dem_file: Path, temp_files: list[Path|None] = [None], delete_org: bool = False):
    """
    Deletes the temporary files created during the depression filling process.
    Also deletes the original DEM file if specified - this is to save space.
    """
    # Delete temporary files
    for temp_file in temp_files:
        if temp_file is not None:
            try:
                temp_file.unlink()
                print(f"[Depression Filler]: Deleted temporary DEM -> {temp_file.name}")

            except OSError as e:
                print(f"[Depression Filler]: WARNING - Failed to delete temporary DEM -> {temp_file.name}")
                continue
    
    # Delete the original DEM if specified
    if delete_org:
        if dem_file.exists():
            try:
                dem_file.unlink()
                print(f"[Depression Filler]: Deleted original DEM -> {dem_file.name}")
        
            except OSError as e:
                print(f"[Depression Filler]: WARNING - Failed to delete original DEM -> {dem_file.name}\n   ERROR: {e}")


def final_cleanup():
    """
    Deletes the temporary directory and any temporary files within it after all processing is complete.
    """
    print("\n[Depression Filler]: Deleting temporary directory and any remaining contents...")
    try:
        if TEMP_DIR.exists():
            shutil.rmtree(TEMP_DIR)
            print(f"[Depression Filler]: Successfully deleted temporary directory:\n   - {TEMP_DIR}")
    except OSError as e:
        print(f"[Depression Filler]: WARNING - Could not delete temp directory:\n   - {TEMP_DIR}\n   ERROR: {e}")
