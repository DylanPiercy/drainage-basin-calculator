"""
depression_filler.py
~ Depression Filler Module
This module provides functionality to fill depressions, and resolve flats,
in Digital Elevation Models using WhiteboxTools.
"""
import whitebox

from pathlib import Path

from utils.paths import FILLED_SUF, FILLED_DIR, TEMP_DIR
from .df_helpers import (init_wbt, check_existence, pad_dem, save_padded_dem,
                        correct_mask, wbt_fill, crop_dem, clean_up, final_cleanup)


def _fill_single_dem(dem_path: Path, wbt: whitebox.WhiteboxTools,
                    pad_crop: bool = True, pad_crop_long: bool = False) -> Path | None:
    """
    Fills depressions in a single DEM file using padding from neighbours.
    If padding and cropping (pad_crop)is enabled, the DEM is padded, saved to a temporary file,
    and then cropped after filling.
    If padding and cropping for longitude (pad_crop_long) is enabled, the DEM is padded only for longitude,
    saved to a temporary file, and then cropped after filling.
    """
    # Define the output files and paths
    out_path = FILLED_DIR / f"{dem_path.stem}{FILLED_SUF}"

    # Delete the output file if it already exists    
    if not check_existence(out_path):
        return None
    
    # If padding and cropping is enabled, pad the DEM and save the temporary file
    if pad_crop or pad_crop_long:
        # Pad the original DEM
        padded_dem, org_profile, padded_transform = pad_dem(dem_path, pad_crop_long)

        # Save the temporary padded dem file for processing
        padded_dem_path = save_padded_dem(dem_path, org_profile, padded_dem, padded_transform)
        if padded_dem_path is None:
            return None

        dem_to_fill = padded_dem_path
    else:
        dem_to_fill = dem_path

    # Correct mask for any missing values
    if not correct_mask(dem_to_fill):
        if dem_path != dem_to_fill:
            clean_up(dem_path, [dem_to_fill])
        else:
            clean_up(dem_path)
        return None

    # Fill the depressions in the DEM using WhiteboxTools
    if not wbt_fill(wbt, dem_to_fill, out_path):
        if dem_path != dem_to_fill:
            clean_up(dem_path, [dem_to_fill])
        else:
            clean_up(dem_path)
        return None

    # If padding and cropping is enabled, crop the filled DEM
    if pad_crop or pad_crop_long:
        # Crop the padded filled DEM
        if not crop_dem(out_path, pad_crop_long):
            if dem_path != dem_to_fill:
                clean_up(dem_path, [dem_to_fill])
            else:
                clean_up(dem_path)
            return None

    # After successful filling, clean up.
    if dem_path != dem_to_fill:
        clean_up(dem_path, [dem_to_fill])
    else:
        clean_up(dem_path)

    return out_path


def fill_dems(dem_files: list[Path], pad_crop: bool = True, pad_crop_long: bool = False) -> list[Path]:
    """
    Main function to fill depressions in all DEM files found in the data directory.
    """
    print("\n[Depression Filler]: Starting depression filler...")
    print(f"[Depression Filler]: Given {len(dem_files)} DEM file(s) to processes")

    # Initialise WhiteboxTools
    try:
        wbt = init_wbt()
    except (ImportError, Exception) as e:
        raise ValueError(e)

    # Ensure necessary directories exist
    FILLED_DIR.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)

    # Initialise counters
    successful_files, total_files = 0, len(dem_files)

    # Initialise list to store filled DEM paths
    filled_dem_paths = []

    # Process each DEM file
    try:
        for i, dem_path in enumerate(dem_files):
            print(f"\n[Depression Filler]: Processing DEM [{i+1}/{total_files}] -> {dem_path.name}")
            filled_dem = _fill_single_dem(dem_path, wbt, pad_crop, pad_crop_long)
            if filled_dem is not None:
                successful_files += 1
                filled_dem_paths.append(filled_dem)
    
    except KeyboardInterrupt:
        raise KeyboardInterrupt("\n[Depression Filler]: EXITING: Process interrupted by user\n")

    except Exception as e:
        raise Exception(f"\n[Depression Filler]: EXITING: An unexpected error occurred during processing:\n   ERROR: {e}\n")

    finally:
        # Final cleanup of temporary directory
        final_cleanup()

        print(f"\n[Depression Filler]: Successfully processed [{successful_files} / {total_files}] DEMs")
        print(f"[Depression Filler]: Filled DEMs saved to:\n   - {FILLED_DIR}\n")

    return filled_dem_paths
