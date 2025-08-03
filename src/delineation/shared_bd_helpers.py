"""
shared_bd_helpers.py
~ Shared Basin Delineator Helpers
This module contains shared helper functions for D8 and D-Infinity basin delineation.
"""
import rasterio
import numpy as np

from pathlib import Path
from rasterio.transform import Affine
from rasterio.crs import CRS


def load_geotiffs(dir_tif: Path, acc_tif: Path) -> \
    tuple[np.ndarray, np.ndarray, float, Affine, CRS, np.ndarray]:
    """
    Load flow direction and accumulation GeoTIFFs.
    """
    # Load flow direction GeoTIFF
    with rasterio.open(dir_tif) as src:
        dir_ma = src.read(1, masked=True)
        dir_dem = dir_ma.data
        mask = dir_ma.mask
        nodata = src.nodata
        transform = src.transform
        crs = src.crs

    # Load flow accumulation GeoTIFF
    with rasterio.open(acc_tif) as src:
        acc_dem = src.read(1)

    if dir_dem is None:
        raise ValueError("Flow direction raster is None")
    if acc_dem is None:
        raise ValueError("Flow accumulation raster is None")

    return dir_dem, acc_dem, nodata, transform, crs, mask


def flood_fill_upstream(nrows: int, ncols: int, upstream: list[list[int]], outlets: list[int]) -> np.ndarray:
    """
    Flood-fill upstream from outlet cells.
    This is a 1D array, where each element is the label of the basin that the cell belongs to.
    """
    print(f"[Delineator]: Flood-filling {len(outlets)} basins... ")

    size = nrows * ncols
    labels = np.zeros(size, dtype=np.int32)
    label_id = 1

    # Flood-fill from each outlet
    for out_idx in outlets:
        if labels[out_idx] != 0:
            continue

        stack = [out_idx]

        while stack:
            cur = stack.pop()
            if labels[cur] != 0:
                continue

            labels[cur] = label_id

            for up in upstream[cur]:
                if labels[up] == 0:
                    stack.append(up)

        label_id += 1

    return labels.reshape((nrows, ncols))
