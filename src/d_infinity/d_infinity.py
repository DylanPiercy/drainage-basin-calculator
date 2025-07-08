#!/usr/bin/env python3

import rasterio
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

from .flow_direction import calc_flow_direction
from .flow_accumulation import calc_flow_accumulation
from utils import parse_args, setup_output_dirs, read_dem, write_tiff


def _compute_direction(dem: np.ndarray, nodata: float, cellsize_x: float, cellsize_y: float):
    """
    Compute D-infinity flow-direction and return angles and receiver tuples.
    """
    print('Computing D-infinity flow direction...')
    angles, recs1, recs2 = calc_flow_direction(dem, cellsize_x, cellsize_y, nodata)

    # TODO: Remove the below check after testing.
    _, _, r1_wts = recs1
    _, _, r2_wts = recs2

    mask = ~np.isnan(angles)
    bad  = np.logical_and(mask, np.abs((r1_wts + r2_wts) - 1.0) > 1e-6)
    if np.any(bad):
        cnt = np.count_nonzero(bad)
        raise ValueError(f"{cnt} cells have weights ≠ 1.0")
    # End of check

    return angles, recs1, recs2


def _compute_accumulation(dem: np.ndarray, nodata: float, rec1: tuple, rec2: tuple):
    """
    Compute D-infinity flow accumulation given numeric receiver arrays.
    """
    print('Computing D-infinity flow accumulation...')
    return calc_flow_accumulation(dem, nodata, rec1, rec2)


def compute_d_infinity(in_dem: Path, out_dir: Path):
    """
    Main function to compute D-infinity flow direction and accumulation
    and save the results as GeoTIFFs.
    """
    print("\nComputing D-infinity...")

    # Setup output directories
    dir_tif, acc_tif = setup_output_dirs(out_dir, in_dem.stem)

    # Read the input DEM
    dem, nodata, transform, profile = read_dem(in_dem)
    cellsize_x = transform.a
    cellsize_y = -transform.e

    # Compute D-infinity flow direction and accumulation
    angles, recs1, recs2 = _compute_direction(dem, nodata, cellsize_x, cellsize_y)
    accumulations = _compute_accumulation(dem, nodata, recs1, recs2)

    # Write the results to GeoTIFFs
    print('\nWriting output GeoTIFFs for D-Infinity...')
    write_tiff(dir_tif, angles, profile, rasterio.float32, np.nan)
    write_tiff(acc_tif, accumulations, profile, rasterio.float64, None)

    # TODO: Remove the below plotting code after testing.
    # Plot the flow accumulation
    # plt.imshow(np.log1p(accumulations),  cmap='viridis')
    # plt.colorbar(label='log(1 + accumulation)')
    # plt.show()
    # End of plotting code

    return dir_tif, acc_tif


if __name__ == '__main__':
    """
    Run the main function when this script is executed.
    """
    # Parse command-line arguments
    args = parse_args()
    in_dem = Path(args.input)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    compute_d_infinity()
