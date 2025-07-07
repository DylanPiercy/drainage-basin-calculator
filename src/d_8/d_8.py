#!/usr/bin/env python3
"""
Command-line tool to run D8 flow-direction and flow-accumulation
and save the results as GeoTIFFs.
"""
import argparse
from pathlib import Path
import numpy as np
import rasterio

from flow_direction_d8 import calc_flow_direction
from flow_accumulation_d8 import calc_flow_accumulation


def _parse_args():
    parser = argparse.ArgumentParser(
        description="Compute D8 flow-direction & accumulation"
    )
    parser.add_argument('-i', '--input', required=True,
                        help='Input DEM GeoTIFF')
    parser.add_argument('-o', '--out-dir', default='outputs',
                        help='Output directory')
    parser.add_argument('--prefix', default=None,
                        help='Prefix for output files')
    return parser.parse_args()


def _setup_dirs(base_dir: Path, stem: str):
    direction_dir = base_dir / "d8_direction"
    acc_dir = base_dir / "d8_accumulation"

    direction_dir.mkdir(parents=True, exist_ok=True)
    acc_dir.mkdir(parents=True, exist_ok=True)

    direction_tif = direction_dir / f"{stem}_d8_dir.tif"
    acc_tif = acc_dir / f"{stem}_d8_acc.tif"

    return direction_tif, acc_tif


def _read_dem(path: Path):
    with rasterio.open(path) as src:
        dem = src.read(1)
        nodata = src.nodata
        transform = src.transform
        profile = src.profile.copy()
    return dem, nodata, transform, profile


def _write_tiff(path: Path, arr, profile, dtype, nodata):
    profile.update({'dtype': dtype, 'count': 1, 'nodata': nodata})
    with rasterio.open(path, 'w', **profile) as dst:
        dst.write(arr.astype(dtype), 1)
    print(f"Wrote {path}")


def main():
    args = _parse_args()
    inp = Path(args.input)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.prefix or inp.stem

    dir_tif, acc_tif = _setup_dirs(out_dir, stem)

    dem, nodata, transform, profile = _read_dem(inp)
    cellsize_x = transform.a
    cellsize_y = -transform.e

    angles, r_rows, r_cols = calc_flow_direction(dem, cellsize_x, cellsize_y, nodata)
    acc = calc_flow_accumulation(dem, nodata, r_rows, r_cols)

    _write_tiff(dir_tif, angles, profile, rasterio.float32, np.nan)
    _write_tiff(acc_tif, acc, profile, rasterio.float64, None)

if __name__ == '__main__':
    main()
