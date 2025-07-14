import whitebox
import rasterio
import concurrent.futures
import numpy as np

from pathlib import Path
from scipy import ndimage

from src.utils.paths import FILLED_SUF, FILLED_DIR, DATA_DIR


# Initialize WhiteboxTools
try:
    _wbt = whitebox.WhiteboxTools()
except Exception as e:
    print("Error initializing WhiteboxTools:\n", e)


def _my_callback(value):
    """Custom callback function to handle progress updates - Limits output."""
    if not "%" in value:
        print(value)


def _fill_single_dem(dem_path: Path) -> Path:
    """
    Fills depressions in a single DEM file and returns the output path.
    This function will be run in parallel for each file.
    """
    out_name = dem_path.stem + FILLED_SUF
    out_file = FILLED_DIR / out_name

    # If filled DEM exists, delete original and skip processing.
    if out_file.exists():
        print(f"Skipping: {out_file.name} already exists.")
        try:
            dem_path.unlink()
            print(f"Deleted original DEM: {dem_path.name}")
        except OSError as e:
            print(f"ERROR deleting {dem_path.name}:\n   {e}")
        return out_file

    print(f"Processing: {dem_path.name}...")
    try:
        # Fill depressions with WhiteboxTools
        _wbt.fill_depressions(dem=str(dem_path), output=str(out_file), callback=_my_callback)

        # Restore ocean and nodata areas in the filled DEM
        with rasterio.open(dem_path) as src, rasterio.open(out_file, 'r+') as dst:
            orig_arr = src.read(1)
            orig_nodata = src.nodata
            arr = dst.read(1)
            nod = dst.nodata

            ocean_mask = (orig_arr == orig_nodata) | (orig_arr <= 0.0)
            kernel = np.ones((3, 3), dtype=int)
            land_neighbors = ndimage.convolve(~ocean_mask, kernel, mode='constant', cval=0)
            coastal_ocean = ocean_mask & (land_neighbors > 0)

            arr[coastal_ocean] = 0
            arr[ocean_mask & ~coastal_ocean] = nod
            dst.write(arr, 1)
        
        print(f"Finished: {out_file.name}")

        # After successful filling, delete the original DEM.
        try:
            dem_path.unlink()
            print(f"Deleted original DEM: {dem_path.name}")
        except OSError as e:
            print(f"ERROR deleting {dem_path.name}:\n   {e}")
        
        return out_file

    except Exception as e:
        print(f"ERROR processing {dem_path.name}:\n   {e}")
        return None


def fill_dems():
    """
    Finds all DEMs and processes them in parallel using a process pool.
    """
    print("\nStarting depression filling process...")
    FILLED_DIR.mkdir(exist_ok=True)
    dem_files = list(DATA_DIR.glob("*.tif"))

    if not dem_files:
        print(f"No DEM files found in:\n   - {DATA_DIR}")
        return

    print(f"\nFound {len(dem_files)} DEM files requiring processing in:\n   - {DATA_DIR}")

    # Use a ProcessPoolExecutor to run tasks on multiple CPU cores
    with concurrent.futures.ProcessPoolExecutor() as executor:
        # The executor.map function applies `process_single_dem` to each item in `dem_files`
        results = list(executor.map(_fill_single_dem, dem_files))

    successful_files = [res for res in results if res is not None]
    print(f"\nAll tasks complete. Successfully processed [{len(successful_files)} / {len(dem_files)}] DEMs.")
    print(f"Filled DEMs saved to:\n   - {FILLED_DIR}.")


if __name__ == "__main__":
    """
    Run the depression filling process for all DEM files in parallel.
    """
    fill_dems()