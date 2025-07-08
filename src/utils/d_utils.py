import rasterio
import argparse
import numpy as np
from pathlib import Path


def parse_args(method: str = "dinfinity"):
    """
    Parse command-line arguments for D-infinity or D8 algorithm.
    """
    method = method.lower()

    if method == "d8":
        algorithm = "D8"
    elif method in ("dinfinity", "d-infinity", "dinf"):
        algorithm = "D-infinity"
    else:
        raise ValueError(f"Unknown method '{method}'; expected 'd8' or 'dinfinity'")

    parser = argparse.ArgumentParser(
        description=f"Compute {algorithm} flow direction and accumulation and save GeoTIFFs"
    )
    parser.add_argument(
        '-i', '--input', required=True,
        help='Input DEM GeoTIFF'
    )
    parser.add_argument(
        '-o', '--out-dir', default='outputs',
        help='Output directory for GeoTIFFs'
    )
    return parser.parse_args()


def setup_output_dirs(base_dir: Path, stem: str, method: str = "dinfinity"):
    """
    Create and return output paths for flow-direction and flow-accumulation TIFFs.
    """
    method = method.lower()

    if method == "d8":
        dir_name    = "d8_direction"
        acc_name    = "d8_accumulation"
        dir_suffix  = "_d8_dir"
        acc_suffix  = "_d8_acc"
    elif method in ("dinfinity", "d-infinity", "dinf"):
        dir_name    = "flow_direction"
        acc_name    = "flow_accumulation"
        dir_suffix  = "_flow_dir"
        acc_suffix  = "_flow_acc"
    else:
        raise ValueError(f"Unknown method '{method}'; expected 'd8' or 'dinfinity'")

    # Make the directories.
    direction_dir = base_dir / dir_name
    acc_dir       = base_dir / acc_name
    direction_dir.mkdir(parents=True, exist_ok=True)
    acc_dir.mkdir(parents=True, exist_ok=True)

    # Build the filenames.
    direction_tif = direction_dir / f"{stem}{dir_suffix}.tif"
    acc_tif       = acc_dir       / f"{stem}{acc_suffix}.tif"

    return direction_tif, acc_tif


def read_dem(path: Path):
    """
    Read DEM array, nodata, affine transform, and profile from GeoTIFF.
    """
    with rasterio.open(path) as src:
        dem = src.read(1)
        nodata = src.nodata
        transform = src.transform
        profile = src.profile.copy()

    return dem, nodata, transform, profile


def write_tiff(path: Path, array: np.ndarray, profile: dict, dtype, nodata):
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
