from pathlib import Path
import whitebox
from tqdm import tqdm

# TODO - Improve output format 

# Initialize WhiteboxTools
wbt = whitebox.WhiteboxTools()

def fill_all_dems():
    """
    Scan the ../data directory for all .tif DEM files, 
    process each by filling depressions, and write outputs
    to ../data/processed with a '_filled' suffix.
    """
    # Determine paths relative to this script
    src_dir = Path(__file__).resolve().parent
    project_root = src_dir.parents[1]
    data_dir = project_root / "data"
    processed_dir = data_dir / "processed"

    # Create the processed directory if it doesn't exist
    processed_dir.mkdir(exist_ok=True)

    dem_files = list(data_dir.glob("*.tif"))
    if not dem_files:
        print("No DEM files found in:", data_dir)
        return

    print(f"Processing {len(dem_files)} DEMs...")

    # Loop over all .tif files in data_dir (non-recursive)
    for dem_path in tqdm(dem_files, desc="DEM Depression Filling", unit="DEM"):
        out_name = dem_path.stem + "_filled.tif"
        out_path = processed_dir / out_name

        if out_path.exists():
            continue  # already processed

        # Run WhiteboxTools fill, with quiet=True to suppress banners
        wbt.fill_depressions(
            dem=str(dem_path),
            output=str(out_path),
            callback=my_callback
        )

def my_callback(value):
    if not "%" in value:
        print(value)

if __name__ == "__main__":
    fill_all_dems()
    print("All DEMs processed and filled depressions saved.")