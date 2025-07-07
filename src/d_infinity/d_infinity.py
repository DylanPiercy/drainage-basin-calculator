#!/usr/bin/env python3

"""
Command-line tool to run D-infinity flow-direction and flow-accumulation
and save the results as GeoTIFFs.
Usage:
    python -m d_infinity_runner -i <input.tif> [--out-dir <dir>]
"""

import argparse
from pathlib import Path
import numpy as np
import rasterio
from flow_direction import calc_flow_direction
from flow_accumulation import calc_flow_accumulation
import matplotlib.pyplot as plt


def _parse_args():
    parser = argparse.ArgumentParser(
        description="Compute D-infinity flow-direction and accumulation and save GeoTIFFs"
    )
    parser.add_argument(
        '-i', '--input', required=True,
        help='Input depression-filled DEM GeoTIFF'
    )
    parser.add_argument(
        '-o', '--out-dir', default='outputs',
        help='Directory to write flow_angle and flow_acc GeoTIFFs'
    )
    parser.add_argument(
        '--prefix', default=None,
        help='Optional prefix for output filenames'
    )
    return parser.parse_args()


def _setup_output_dirs(base_dir: Path, stem: str):
    """
    Create and return output directories for flow direction and accumulation.
    """
    direction_dir = base_dir / "flow_direction"
    acc_dir = base_dir / "flow_accumulation"

    direction_dir.mkdir(parents=True, exist_ok=True)
    acc_dir.mkdir(parents=True, exist_ok=True)

    direction_tif = direction_dir / f"{stem}_flow_dir.tif"
    acc_tif = acc_dir / f"{stem}_flow_acc.tif"

    return direction_tif, acc_tif


def _read_dem(input_path: Path):
    """
    Read DEM array, nodata, affine transform, and profile from GeoTIFF.
    """
    with rasterio.open(input_path) as src:
        dem = src.read(1)
        nodata = src.nodata
        transform = src.transform
        profile = src.profile.copy()

    return dem, nodata, transform, profile


def _compute_direction(dem: np.ndarray, nodata: float, cellsize_x: float, cellsize_y: float):
    """
    Compute D-infinity flow-direction and return angles and receiver tuples.
    """
    print('Computing D-infinity flow direction...')
    angles, recs1, recs2 = calc_flow_direction(dem, cellsize_x, cellsize_y, nodata)

    # TODO: Remove the below check after testing.
    r1_rows, r1_cols, r1_wts = recs1
    r2_rows, r2_cols, r2_wts = recs2

    mask = ~np.isnan(angles)
    bad  = np.logical_and(mask, np.abs((r1_wts + r2_wts) - 1.0) > 1e-6)
    if np.any(bad):
        cnt = np.count_nonzero(bad)
        raise ValueError(f"{cnt} cells have weights ≠ 1.0")

    return angles, recs1, recs2


def _compute_accumulation(dem: np.ndarray, nodata: float, rec1: tuple, rec2: tuple):
    """
    Compute D-infinity flow accumulation given numeric receiver arrays.
    """
    print('Computing D-infinity flow accumulation...')
    return calc_flow_accumulation(dem, nodata, rec1, rec2)


def _write_tiff(path: Path, array: np.ndarray, profile: dict, dtype, nodata):
    """
    Write a single-band GeoTIFF with updated profile settings.
    """
    profile.update({
        'dtype': dtype,
        'count': 1,
        'nodata': nodata
    })

    with rasterio.open(path, 'w', **profile) as dst:
        dst.write(array.astype(dtype), 1)

    print(f"Wrote {path}")


def main():
    # Parse command-line arguments
    args = _parse_args()
    input_path = Path(args.input)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.prefix or input_path.stem

    # Setup output directories
    direction_tif, acc_tif = _setup_output_dirs(out_dir, stem)

    # Read the input DEM
    dem, nodata, transform, profile = _read_dem(input_path)
    cellsize_x = transform.a
    cellsize_y = -transform.e

    # Compute D-infinity flow direction and accumulation
    angles, recs1, recs2 = _compute_direction(dem, nodata, cellsize_x, cellsize_y)
    accumulations = _compute_accumulation(dem, nodata, recs1, recs2)

    # Write the results to GeoTIFFs
    _write_tiff(direction_tif, angles, profile, rasterio.float32, np.nan)
    _write_tiff(acc_tif, accumulations, profile, rasterio.float64, None)

    # TODO: Remove the below plotting code after testing.
    # Plot the flow accumulation
    plt.imshow(np.log1p(accumulations),  cmap='viridis')
    plt.colorbar(label='log(1 + accumulation)')
    plt.show()


if __name__ == '__main__':
    main()
