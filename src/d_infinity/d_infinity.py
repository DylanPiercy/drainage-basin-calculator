#!/usr/bin/env python3

"""
Command-line tool to run D-infinity flow-direction and flow-accumulation
and save the results as GeoTIFFs.
Usage:
    python d_infinity_runner.py --input <input.tif> [--out-dir <dir>]
"""

import sys
from pathlib import Path
import argparse
import rasterio
import numpy as np
from flow_direction import d_infinity_flow_direction
from flow_accumulation import flow_accumulation


def parse_args():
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


def main():
    args = parse_args()
    input_path = Path(args.input)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Derive stems
    stem = args.prefix or input_path.stem

    direction_dir = out_dir / "flow_direction"
    accumulation_dir = out_dir / "flow_accumulation"
    direction_dir.mkdir(parents=True, exist_ok=True)
    accumulation_dir.mkdir(parents=True, exist_ok=True)

    direction_tif = direction_dir / f"{stem}_flow_angle.tif"
    acc_tif = accumulation_dir / f"{stem}_flow_acc.tif"

    # Read DEM
    with rasterio.open(input_path) as src:
        dem = src.read(1)
        nodata = src.nodata
        transform = src.transform
        profile = src.profile.copy()

    # Compute cell sizes
    cellsize_x = transform.a
    cellsize_y = -transform.e

    # Compute flow directions and weights
    directions, receivers1_row, receivers1_col, receivers1_weight, receivers2_row, receivers2_col, receivers2_weight = d_infinity_flow_direction(
        dem, cellsize_x, cellsize_y, nodata
        )

    # Compute flow accumulation
    accumulations = flow_accumulation(
        dem, nodata, receivers1_row, receivers1_col, receivers1_weight, receivers2_row, receivers2_col, receivers2_weight
        )

    # Write flow direction GeoTIFF
    profile.update(**{
        'dtype': rasterio.float32,
        'count': 1,
        'nodata': np.nan
    })
    with rasterio.open(direction_tif, 'w', **profile) as dst:
        dst.write(directions.astype(np.float32), 1)
    print(f"Wrote flow direction to {direction_tif}")

    # Write flow accumulation GeoTIFF
    profile.update(dtype=rasterio.float64, nodata=None)
    with rasterio.open(acc_tif, 'w', **profile) as dst:
        dst.write(accumulations, 1)
    print(f"Wrote flow accumulation to {acc_tif}")


if __name__ == '__main__':
    main()
