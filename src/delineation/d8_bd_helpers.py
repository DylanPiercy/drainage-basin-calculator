"""
d8_bd_helpers.py
~ D8 Basin Delineator Helpers
This module contains helper functions for d8_basin_delineator.py.
"""
import math
import numpy as np

from utils.constants import nbr_offsets, OUTLET_THRESHOLD


def reconstruct_receivers_d8(dir_dem: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """
    From a D8 flow-direction angle raster, pick each cell’s single downstream neighbour by
    flooring the angle to the nearest 45° sector.
    """
    nrows, ncols = dir_dem.shape

    r_rows = np.zeros((nrows ,ncols), dtype=int)
    r_cols = np.zeros((nrows, ncols), dtype=int)

    # Loop over every cell except the border cells
    for i in range(nrows):
        for j in range(ncols):

            angle = dir_dem[i, j]

            if math.isnan(angle):
                # If angle is NaN, set to self-receive
                r_rows[i, j] = i
                r_cols[i, j] = j
            else:
                # Convert angle to neighbour offset
                facet = int(angle // 45) % 8

                # Get offset
                di, dj = nbr_offsets[facet]

                ri, rj = i + di, j + dj

                # If receiver goes out of bounds, mark cell as self-receiving
                if 0 <= ri < nrows and 0 <= rj < ncols:
                    r_rows[i, j] = ri
                    r_cols[i, j] = rj
                else:
                    # Self-receivers stay at current location
                    r_rows[i, j] = i
                    r_cols[i, j] = j

    return r_rows, r_cols


def identify_outlets_d8(dir_dem: np.ndarray, acc_dem: np.ndarray, mask: np.ndarray) -> list[int]:
    """
    Identify outlet cells as those whose flow receiver lies outside the grid or on masked ground,
    or are pits/flats with sufficient accumulation. Outlets must be above the OUTLET_THRESHOLD.
    """
    nrows, ncols = dir_dem.shape
    outlets = []

    print(f"[Delineator]: Finding outlets with an outlet threshold of {OUTLET_THRESHOLD} or greater")

    for i in range(nrows):
        for j in range(ncols):
            # Skip masked cells
            if mask[i,j]:
                continue
            # Skip cells with low flow accumulation
            if acc_dem[i,j] < OUTLET_THRESHOLD:
                continue

            angle = dir_dem[i, j]

            # If the cell is a pit or flat (NaN angle), it's an outlet.
            if math.isnan(angle):
                outlets.append(i * ncols + j)
                continue

            facet = int(angle // 45) % 8
            di, dj = nbr_offsets[facet]
            ni, nj = i + di, j + dj

            # True outlet if neighbour is off‐grid or masked
            if (
                ni < 0 or ni >= nrows or
                nj < 0 or nj >= ncols or
                mask[ni, nj]
            ):
                outlets.append(i * ncols + j)

    return outlets


def build_reverse_adjacency_d8(nrows: int, ncols: int, r_rows: np.ndarray, r_cols: np.ndarray, mask: np.ndarray) -> list[list[int]]:
    """
    Build reverse adjacency list for upstream cells.
    This is a list of lists, where each list contains the indices of all cells that flow into the cell at the index.
    """
    size = nrows * ncols
    upstream = [[] for _ in range(size)]

    for i in range(nrows):
        for j in range(ncols):
            if mask[i, j]:
                continue

            idx = i * ncols + j
            ri, rj = r_rows[i, j], r_cols[i, j]

            # If receiver is inside the grid and not masked, link it
            if 0 <= ri < nrows and 0 <= rj < ncols and not mask[ri, rj]:
                upstream[ri * ncols + rj].append(idx)

    return upstream
