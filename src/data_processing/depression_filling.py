import whitebox
import rasterio
import numpy as np

from pathlib import Path
from scipy import ndimage


# Initialize WhiteboxTools
_wbt = whitebox.WhiteboxTools()


def _find_dems():
    """
    Scan the ../data directory for all .tif DEM files to process.
    Creates a directory for processed files if it doesn't exist.
    """
    # Determine path of the project root
    src_dir = Path(__file__).resolve().parent
    project_root = src_dir.parents[1]

    # Define data directories
    data_dir = project_root / "data"
    processed_dir = data_dir / "filled"

    # Create the processed directory if it doesn't exist
    processed_dir.mkdir(exist_ok=True)

    # Find all .tif files in the data directory
    dem_files = list(data_dir.glob("*.tif"))

    # If no DEM files found, print a message and return
    if not dem_files:
        print("No DEM files found in:", data_dir)
        return

    return dem_files, processed_dir


def _my_callback(value):
    """
    Custom callback function to handle progress updates - Limits output.
    """
    if not "%" in value:
        print(value)


def _fill_dem(dem_path, out_path):
    """
    Fill depressions in a single DEM file using WhiteboxTools.
    """
    # Read original DEM to preserve ocean mask
    with rasterio.open(dem_path) as src:
        orig_arr = src.read(1)
        orig_nodata = src.nodata

    # Fill depressions with WhiteboxTools
    _wbt.fill_depressions(
        dem=str(dem_path),
        output=str(out_path),
        callback=_my_callback
    )

    # Restore ocean and nodata areas in the filled DEM
    with rasterio.open(out_path, 'r+') as dst:
        arr = dst.read(1)
        nod = dst.nodata

        # Mask ocean where original DEM was nodata or at/below sea level
        ocean_mask = (orig_arr == orig_nodata) | (orig_arr <= 0.0)

        # Find coastal ocean cells (ocean cells with ≥1 land neighbour)
        kernel = np.ones((3, 3), dtype=int)
        land_mask = ~ocean_mask
        land_neighbors = ndimage.convolve(land_mask.astype(int), kernel, mode='constant', cval=0)
        coastal_ocean = ocean_mask & (land_neighbors > 0)

        arr[coastal_ocean] = 0
        arr[ocean_mask & ~coastal_ocean] = nod

        dst.write(arr, 1)


def _fill_all_dems(dem_files, processed_dir):
    """
    Fill depressions in all DEM files found in the data directory.
    Outputs are saved in the processed directory with a '_filled' suffix.
    """
    dem_num = 0
    all_dems_count = len(dem_files)

    print(f"Processing {all_dems_count} DEMs...")

    # Loop over all .tif files in data_dir (non-recursive)
    for dem_path in dem_files:
        dem_num += 1

        print(f"[{dem_num} / {all_dems_count}] Filling depressions in {dem_path}...")

        # Set output path
        out_name = dem_path.stem + "_filled.tif"
        out_path = processed_dir / out_name

        # Check if output already exists
        if out_path.exists():
            print(f"[{dem_num} / {all_dems_count}] Done: Output already exists: {out_path}. Skipping...")
            continue

        # Fill depressions in the DEM
        try:
            _fill_dem(dem_path, out_path)
            print(f"[{dem_num} / {all_dems_count}] Done: Filled depressions saved to {out_path}.")

        except Exception as e:
            print(f"[{dem_num} / {all_dems_count}] Error: Failed to process {dem_path}: {e}")
            continue        


def process_single_dem(dem_path, filled_dir):
    """
    Public function to fill depressions in a single DEM file.
    """
    # Check if the processed directory exists, create if not
    filled_dir.mkdir(exist_ok=True)

    # Set output path for the filled DEM
    filled_dem = filled_dir / (dem_path.stem + "_filled.tif")

    # If the filled DEM already exists, skip processing
    if filled_dem.exists():
        print(f"Filled DEM already exists: {filled_dem}. Skipping...")
        return filled_dem

    # Fill depressions in the specified DEM file
    _fill_dem(dem_path, filled_dem)
    print(f"Filled depressions in {dem_path}.\nOutput saved to {filled_dir}.")

    return filled_dem


def process_dems():
    """
    Public function to initiate the depression filling process.
    Scans for DEM files and processes them.
    """
    # Find all DEM files in the data directory
    dem_files, processed_dir = _find_dems()

    # If no DEM files found, print a message and return
    if dem_files is None:
        print("No DEM files found to process.")
        return
    
    print(f"Found {len(dem_files)} DEM files to process in {processed_dir}.")

    # Fill depressions in all DEMs
    _fill_all_dems(dem_files, processed_dir)

    print(f"All DEMs processed. Filled DEMs saved to {processed_dir}.")


if __name__ == "__main__":
    """
    Run the depression filling process.
    """
    process_dems()
