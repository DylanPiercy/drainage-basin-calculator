#!/usr/bin/env python3

import rasterio
import numpy as np
from pathlib import Path

from flow_direction_d8 import calc_flow_direction
from flow_accumulation_d8 import calc_flow_accumulation
from utils import parse_args, setup_output_dirs, read_dem, write_tiff


def compute_d8():
    """
    Main function to compute D8 flow direction and accumulation
    and save the results as GeoTIFFs.
    """
    # Parse command-line arguments
    args = parse_args("d8")
    inp = Path(args.input)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.prefix or inp.stem

    # Setup output directories
    dir_tif, acc_tif = setup_output_dirs(out_dir, stem, "d8")

    # Read the input DEM
    dem, nodata, transform, profile = read_dem(inp)
    cellsize_x = transform.a
    cellsize_y = -transform.e

    # Compute D8 flow direction and accumulation
    print('Computing D8 flow direction...')
    angles, r_rows, r_cols = calc_flow_direction(dem, cellsize_x, cellsize_y, nodata)
    
    print('Computing D8 flow accumulation...')
    acc = calc_flow_accumulation(dem, nodata, r_rows, r_cols)

    # Write the results to GeoTIFFs
    print('Writing output GeoTIFFs...')
    write_tiff(dir_tif, angles, profile, rasterio.float32, np.nan)
    write_tiff(acc_tif, acc, profile, rasterio.float64, None)

    return dir_tif, acc_tif


if __name__ == '__main__':
    """
    Run the main function when this script is executed.
    """
    compute_d8()
