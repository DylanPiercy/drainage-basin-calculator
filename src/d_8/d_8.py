import numpy as np
import rasterio
from pathlib import Path

from data_processing.tile_finder import read_tile_with_padding
from .flow_dir_d8    import calc_flow_direction
from .flow_acc_d8    import calc_flow_accumulation
from utils           import setup_output_dirs, write_tiff

def compute_d8(in_dem: Path):
    """
    Compute D8 flow‐direction & accumulation *per tile* (with 1‐cell padding),
    then write out two GeoTIFFs (angles and accumulation).
    """
    print("\nComputing D8 for tile:", in_dem.name)

    # Prepare output paths
    dir_tif, acc_tif = setup_output_dirs(in_dem.stem, "d8")

    # Read a tile + 1‐cell padding from neighbours
    padded_dem, transform, profile = read_tile_with_padding(in_dem)
    cellsize_x = transform.a
    cellsize_y = -transform.e
    nodata     = profile.get("nodata")

    # 1) Flow‐direction on padded DEM
    angles_p, r_rows_p, r_cols_p = calc_flow_direction(
        padded_dem, cellsize_x, cellsize_y, nodata
    )
    # Extract original interior
    angles = angles_p[1:-1,1:-1]
    r_rows = r_rows_p[1:-1,1:-1]
    r_cols = r_cols_p[1:-1,1:-1]

    # Write *only* the angle‐band out here
    profile.update({
        "dtype":      rasterio.float32,
        "count":      1,
        "nodata":     np.nan,
        "transform":  transform
    })
    write_tiff(dir_tif, angles.astype(np.float32), profile,
               dtype=rasterio.float32, nodata=np.nan)

    # 2) Flow‐accumulation on padded arrays
    acc_p = calc_flow_accumulation(
        padded_dem, nodata, r_rows_p, r_cols_p
    )
    acc   = acc_p[1:-1,1:-1]

    # Write accumulation
    profile.update({
        "dtype":  rasterio.float64,
        "count":  1,
        "nodata": None
    })
    write_tiff(acc_tif, acc, profile,
               dtype=rasterio.float64, nodata=None)

    print("  → Wrote direction to:", dir_tif)
    print("  → Wrote accumulation to:", acc_tif)
    return dir_tif, acc_tif


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        print("Usage: python d_8.py <input_tile.tif>"); sys.exit(1)
    compute_d8(Path(sys.argv[1]))
