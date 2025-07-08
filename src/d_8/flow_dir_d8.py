import math
import numpy as np

from numba import njit, prange
from utils import neighbour_offsets


@njit(parallel=True)
def _calc_flow_direction_d8(dem, cellsize_x, cellsize_y, nodata):
    """
    Numba-parallel D8 flow-direction: choose the single steepest drop neighbor.
    Returns angles (facet*45°) and receiver row/col arrays.
    """
    # Dimensions of the DEM
    nrows, ncols = dem.shape

    # Output arrays
    angles = np.full((nrows, ncols), np.nan, dtype=np.float64)
    r_rows = np.full((nrows, ncols), -1, dtype=np.int32)
    r_cols = np.full((nrows, ncols), -1, dtype=np.int32)

    # Iterate over interior cells (skips borders as they don't have 3x3 neighbours)
    for i in prange(1, nrows-1):
        for j in range(1, ncols-1):
            z0 = dem[i, j]

            # Skip nodata cells
            if z0 == nodata or math.isnan(z0):
                continue

            best_drop = 0.0
            best_facet = -1

            # TODO: Test if using neighbour_offsets shape[0] yeilds the same result
            # Examine the 8 neighbors
            for facet in range(8):
                drow, dcol = neighbour_offsets[facet]
                ni = i + drow
                nj = j + dcol
                z1 = dem[ni, nj]

                # Skip if neighbor is nodata or out of bounds
                if z1 == nodata or math.isnan(z1):
                    continue

                # Compute drop per unit distance
                dx = dcol * cellsize_x
                dy = -drow * cellsize_y
                dist = math.hypot(dx, dy)
                drop = (z0 - z1) / dist

                # Check if this neighbor is the steepest
                if drop > best_drop:
                    best_drop = drop
                    best_facet = facet

            if best_facet >= 0:
                # Set flow direction and receiver
                angles[i, j] = best_facet * 45.0
                drow, dcol = neighbour_offsets[best_facet]
                r_rows[i, j] = i + drow
                r_cols[i, j] = j + dcol
            else:
                # Pit or flat: self-receive
                angles[i, j] = np.nan
                r_rows[i, j] = i
                r_cols[i, j] = j

    return angles, r_rows, r_cols


def calc_flow_direction(dem, cellsize_x, cellsize_y, nodata):
    """Wrapper for Numba-accelerated D8 flow-direction."""
    return _calc_flow_direction_d8(dem, cellsize_x, cellsize_y, nodata)