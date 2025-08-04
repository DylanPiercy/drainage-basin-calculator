"""
d8_bd_helpers.py
~ D8 Basin Delineator Helpers
This module contains helper functions for d8_basin_delineator.py
"""
import numpy as np

from utils.constants import OUTLET_THRESHOLD


def identify_outlets_d8(r_rows: np.ndarray, r_cols: np.ndarray, accumulations: np.ndarray, mask: np.ndarray) -> list[int]:
    """
    Identify outlet cells as those whose flow receiver lies outside the grid, on masked ground,
    or are terminated in pits with sufficient accumulation.
    """
    nrows, ncols = accumulations.shape
    outlets = []

    for i in range(nrows):
        for j in range(ncols):
            if mask[i, j]:
                continue
            if accumulations[i, j] < OUTLET_THRESHOLD:
                continue

            ri, rj = r_rows[i, j], r_cols[i, j]

            # Outlet if self-receiving (pit/flat)
            if ri == i and rj == j:
                outlets.append(i * ncols + j)
                continue

            # Outlet if receiver is off-grid or masked
            if (
                ri < 0 or ri >= nrows or
                rj < 0 or rj >= ncols or
                mask[ri, rj]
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
