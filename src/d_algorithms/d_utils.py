"""
d_utils.py
~ Directional Algorithms Utilities
Utility functions for the D8 and D-Infinity flow direction and accumulation algorithms.
"""
import rasterio
import numpy as np
from pathlib import Path

from utils.paths import (D8_DIR_DIR, D8_ACC_DIR, DINF_DIR_DIR, DINF_ACC_DIR,
                    D8_DIR_SUF, D8_ACC_SUF, DINF_DIR_SUF, DINF_ACC_SUF)


def setup_output_dirs(stem: str, method: str = "dinf") -> tuple[Path, Path]:
    """
    Create and return output paths for flow-direction and flow-accumulation TIFFs.
    """
    method = method.lower()

    if method == "d8":
        direction_dir   = D8_DIR_DIR
        acc_dir         = D8_ACC_DIR
        dir_suffix      = D8_DIR_SUF
        acc_suffix      = D8_ACC_SUF
    elif method in ("dinfinity", "dinf"):
        direction_dir   = DINF_DIR_DIR
        acc_dir         = DINF_ACC_DIR
        dir_suffix      = DINF_DIR_SUF
        acc_suffix      = DINF_ACC_SUF
    else:
        raise ValueError(f"Unknown method '{method}'; expected 'd8' or 'dinfinity'")

    # Make the directories.
    direction_dir.mkdir(parents=True, exist_ok=True)
    acc_dir.mkdir(parents=True, exist_ok=True)

    # Build the filenames.
    direction_tif = direction_dir / f"{stem}{dir_suffix}"
    acc_tif       = acc_dir       / f"{stem}{acc_suffix}"

    return direction_tif, acc_tif


def read_dem(path: Path):
    """
    Read DEM array, nodata, affine transform, profile, and mask from GeoTIFF.
    """
    with rasterio.open(path) as src:
        dem = src.read(1, masked=True)
        nodata = src.nodata
        transform = src.transform
        profile = src.profile.copy()
    
    data = dem.data
    mask = dem.mask

    return data, nodata, transform, profile, mask


def write_tiff(path: Path, array: np.ndarray, profile: dict, dtype, nodata: float, code: str):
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

    print(f"[{code}]: Wrote: {path}")
