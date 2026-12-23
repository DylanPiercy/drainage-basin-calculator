"""
flow_dir_d8.py
~ D8 Flow Direction
This module contains the D8 flow direction algorithm.
"""

import math

import numpy as np
from numba import njit, prange

from utils.constants import nbr_offsets


@njit(parallel=True)
def _calc_flow_direction_d8_parallel(
    dem: np.ndarray, nodata: float, cellsize_x: np.ndarray, cellsize_y: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Numba-parallel D8 flow-direction: choose the single steepest drop neighbour from current cell.
    Returns angles (facet*45°) and receiver row/col arrays.
    """
    # Dimensions of the DEM
    nrows, ncols = dem.shape

    # Output arrays
    angles = np.full((nrows, ncols), nodata, dtype=np.float64)
    r_rows = np.full((nrows, ncols), -1, dtype=np.int32)  # receiver rows
    r_cols = np.full((nrows, ncols), -1, dtype=np.int32)  # receiver columns

    # Iterate over interior cells (skips borders as they don't have 3x3 neighbours)
    for i in prange(1, nrows - 1):
        for j in range(1, ncols - 1):
            # Skip nodata cells
            z0 = dem[i, j]
            if z0 == nodata or math.isnan(z0):
                continue

            best_drop = 0.0
            best_facet = -1

            # Examine the neighbours
            for facet in range(nbr_offsets.shape[0]):
                drow, dcol = nbr_offsets[facet]
                ni = i + drow
                nj = j + dcol

                # Skip nodata neighbour cells
                z1 = dem[ni, nj]
                if z1 == nodata or math.isnan(z1):
                    continue

                # Compute drop per unit distance
                dx = dcol * cellsize_x[i]
                dy = -drow * cellsize_y[i]
                dist = math.hypot(dx, dy)
                drop = (z0 - z1) / dist

                # Check if this neighbour is the steepest
                if drop > best_drop:
                    best_drop = drop
                    best_facet = facet

            if best_facet >= 0:
                # Set flow direction and receiver
                angles[i, j] = best_facet * 45.0
                drow, dcol = nbr_offsets[best_facet]
                r_rows[i, j] = i + drow
                r_cols[i, j] = j + dcol
            else:
                # Self-receive
                angles[i, j] = np.nan
                r_rows[i, j] = i
                r_cols[i, j] = j

    return angles, r_rows, r_cols


def calc_flow_direction_d8(
    dem: np.ndarray, nodata: float, cellsize_x: float | np.ndarray, cellsize_y: float | np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Wrapper for Numba-accelerated D8 flow-direction algorithm.
    """
    # Accept constant dimensions as well as per-row dimensions (in metres).
    widths = np.broadcast_to(np.asarray(cellsize_x, dtype=np.float64), (dem.shape[0],))
    heights = np.broadcast_to(np.asarray(cellsize_y, dtype=np.float64), (dem.shape[0],))
    return _calc_flow_direction_d8_parallel(dem, nodata, widths, heights)
