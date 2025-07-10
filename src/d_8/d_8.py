#!/usr/bin/env python3

import rasterio
import numpy as np
from pathlib import Path

from .flow_dir_d8 import calc_flow_direction
from .flow_acc_d8 import calc_flow_accumulation
from utils import parse_args, setup_output_dirs, read_dem, write_tiff


def compute_d8(in_dem: Path):
    """
    Main function to compute D8 flow direction and accumulation
    and save the results as GeoTIFFs.
    """
    print("\nComputing D8...")

    # Setup output directories
    dir_tif, acc_tif = setup_output_dirs(in_dem.stem, "d8")

    # Read the input DEM
    dem, nodata, transform, profile = read_dem(in_dem)
    cellsize_x = transform.a
    cellsize_y = -transform.e

    # Compute D8 flow direction and accumulation
    print('Computing D8 flow direction...')
    angles, r_rows, r_cols = calc_flow_direction(dem, cellsize_x, cellsize_y, nodata)
    
    print('Computing D8 flow accumulation...')
    acc = calc_flow_accumulation(dem, nodata, r_rows, r_cols)

    # Write the results to GeoTIFFs
    print('\nWriting output GeoTIFFs for D8...')
    write_tiff(dir_tif, angles, profile, rasterio.float32, np.nan)
    write_tiff(acc_tif, acc, profile, rasterio.float64, None)

    return dir_tif, acc_tif


if __name__ == '__main__':
    """
    Run the main function when this script is executed.
    """
    import sys

    # Check for correct number of command-line arguments
    if len(sys.argv) != 2:
        print("Usage: python d_8.py <input_dem.tif>")
        exit(1)

    # Parse command-line arguments
    in_dem = Path(sys.argv[1])

    # Compute D8 flow direction and accumulation
    _, _ = compute_d8(in_dem)
