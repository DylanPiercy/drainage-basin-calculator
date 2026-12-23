"""
d_utils.py
~ D-Algorithms Utilities
Utility functions for the D8 and D-Infinity flow direction and accumulation algorithms.
"""

from pathlib import Path

import numpy as np
import rasterio

from config import Config

# The offsets to the eight neighbouring cells relative to a central cell
nbr_offsets = np.array(
    [
        (-1, 0),  # North
        (-1, +1),  # Northeast
        (0, +1),  # East
        (+1, +1),  # Southeast
        (+1, 0),  # South
        (+1, -1),  # Southwest
        (0, -1),  # West
        (-1, -1),  # Northwest
    ],
    dtype=np.int64,
)

# The angles corresponding to the neighbour offsets in radians (D-Infinity)
nbr_angles = np.array(
    [
        np.pi / 2,  # North
        np.pi / 4,  # Northeast
        0,  # East
        -np.pi / 4,  # Southeast
        -np.pi / 2,  # South
        -3 * np.pi / 4,  # Southwest
        np.pi,  # West (also -np.pi)
        3 * np.pi / 4,  # Northwest
    ],
    dtype=np.float64,
)


def setup_output_dirs(stem: str, method: str = "dinf", *, config: Config) -> tuple[Path, Path]:
    """
    Return configured output paths for flow-direction and flow-accumulation TIFFs.
    """
    method = method.lower()

    if method == "d8":
        direction_dir = config.paths.d8_direction_dir
        acc_dir = config.paths.d8_accumulation_dir
        dir_suffix = "_d8_dir.tif"
        acc_suffix = "_d8_acc.tif"
    elif method in ("dinfinity", "dinf"):
        direction_dir = config.paths.dinf_direction_dir
        acc_dir = config.paths.dinf_accumulation_dir
        dir_suffix = "_dinf_dir.tif"
        acc_suffix = "_dinf_acc.tif"
    else:
        raise ValueError(f"Unknown method '{method}'; expected 'd8' or 'dinfinity'")

    # Build the filenames.
    direction_tif = direction_dir / f"{stem}{dir_suffix}"
    acc_tif = acc_dir / f"{stem}{acc_suffix}"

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
    mask = np.ma.getmaskarray(dem)  # Always return a full-size Boolean mask.

    return data, nodata, transform, profile, mask


def write_tiff(path: Path, array: np.ndarray, profile: dict, dtype, nodata: float, code: str):
    """
    Write a single-band GeoTIFF with updated profile settings.
    """
    profile.update({"dtype": dtype, "count": 1, "nodata": nodata})

    with rasterio.open(path, "w", **profile) as dst:
        dst.write(array.astype(dtype), 1)

    print(f"[{code}]: Wrote: {path}")
