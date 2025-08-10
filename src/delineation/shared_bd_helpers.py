"""
shared_bd_helpers.py
~ Shared Basin Delineator Helpers
This module contains shared helper functions for D8 and D-Infinity basin delineation.
"""
import rasterio
import numpy as np

from pathlib import Path


def load_geotiffs(acc_tif: Path) -> tuple:
    """
    Load flow accumulation GeoTIFF data.
    """
    with rasterio.open(acc_tif) as src:
        acc_ma = src.read(1, masked=True)
        acc_dem = acc_ma.data
        mask = acc_ma.mask
        nodata = src.nodata
        transform = src.transform
        crs = src.crs

    if acc_dem is None:
        raise ValueError("Flow accumulation raster is None")

    return acc_dem, transform, crs, mask, nodata


# def flood_fill_upstream(nrows: int, ncols: int, upstream: list[list[int]], outlets: list[int]) -> np.ndarray:
#     """
#     Flood-fill upstream from outlet cells.
#     This is a 1D array, where each element is the label of the basin that the cell belongs to.
#     """
#     print(f"[Delineator]: Flood-filling {len(outlets)} basins... ")

#     size = nrows * ncols
#     labels = np.zeros(size, dtype=np.int32)
#     label_id = 1

#     # Flood-fill from each outlet
#     for out_idx in outlets:
#         if labels[out_idx] != 0:
#             continue

#         stack = [out_idx]

#         while stack:
#             cur = stack.pop()
#             if labels[cur] != 0:
#                 continue

#             labels[cur] = label_id

#             for up in upstream[cur]:
#                 if labels[up] == 0:
#                     stack.append(up)

#         label_id += 1

#     return labels.reshape((nrows, ncols))


def flood_fill_upstream(nrows, ncols, neighbors, offsets, outlets):
    print(f"[Delineator]: Flood-filling {len(outlets)} basins... ")
    size   = nrows * ncols
    labels = np.zeros(size, dtype=np.int32)
    label  = 1

    for out_idx in outlets:
        if labels[out_idx] != 0:
            continue
        stack = [out_idx]
        while stack:
            cur = stack.pop()
            if labels[cur] != 0:
                continue
            labels[cur] = label
            start, end = offsets[cur], offsets[cur+1]
            up = neighbors[start:end]
            # Only push unlabeled
            unlabeled = up[labels[up] == 0]
            if unlabeled.size:
                # list.extend of ndarray is fine
                stack.extend(unlabeled.tolist())
        label += 1

    return labels.reshape((nrows, ncols))
