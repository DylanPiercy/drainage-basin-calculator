import math
import numpy as np

from numba import njit, prange
from utils.constants import nbr_offsets


@njit
def _compute_plane_gradient(z0, dx1, dy1, z1, dx2, dy2, z2):
    '''
    Compute plane gradient in x and y direction given center and two neighbor elevations.
    '''
    det = dx1 * dy2 - dx2 * dy1

    if det == 0.0:
        return 0.0, 0.0

    dz1 = z1 - z0
    dz2 = z2 - z0

    slope_x = (dy2 * dz1 - dy1 * dz2) / det
    slope_y = (-dx2 * dz1 + dx1 * dz2) / det

    return slope_x, slope_y


@njit
def _evaluate_facet(dem, cellsize_x, cellsize_y, nodata, i, j, facet):
    '''
    Compute slope and angle for a given facet around cell (i,j).
    Returns (slope, angle) or (-1.0, 0.0) if invalid.
    '''
    drow, dcol = nbr_offsets[facet]
    facet2 = (facet + 1) & 7

    drow2, dcol2 = nbr_offsets[facet2]

    n1r, n1c = i + drow, j + dcol
    n2r, n2c = i + drow2, j + dcol2

    z0 = dem[i, j]
    z1 = dem[n1r, n1c]
    z2 = dem[n2r, n2c]

    if z1 == nodata or z2 == nodata or math.isnan(z0):
        return -1.0, 0.0

    dx1 = dcol * cellsize_x
    dy1 = -drow * cellsize_y
    dx2 = dcol2 * cellsize_x
    dy2 = -drow2 * cellsize_y

    slope_x, slope_y = _compute_plane_gradient(z0, dx1, dy1, z1, dx2, dy2, z2)
    slope = math.hypot(slope_x, slope_y)

    math_angle = math.degrees(math.atan2(-slope_y, -slope_x))

    # Convert the mathematical angle (0° = East) to a compass angle
    # (0° = North) to match the nbr_offsets convention.
    angle = (450.0 - math_angle) % 360.0

    return slope, angle


@njit
def _assign_receivers(angles, r1_rows, r1_cols, r1_wts, r2_rows, r2_cols, r2_wts, i, j):
    '''
    Given best angle at (i,j), assign primary and secondary receiver cells and weights.
    '''
    best_angle = angles[i, j]

    # If the best angle is NaN, no valid flow direction was found.
    if math.isnan(best_angle):
        # Self-receive for pits/flats
        r1_rows[i, j] = i
        r1_cols[i, j] = j
        r1_wts[i, j]  = 1.0
        r2_rows[i, j] = i
        r2_cols[i, j] = j
        r2_wts[i, j]  = 0.0
        return

    # Determine the facet and split weights based on the best angle
    facet = int(best_angle // 45.0) & 7
    drow1, dcol1 = nbr_offsets[facet]

    facet2 = (facet + 1) & 7
    drow2, dcol2 = nbr_offsets[facet2]

    frac = (best_angle % 45.0) / 45.0
    w1 = 1.0 - frac
    w2 = frac

    # Assign values to the receiver arrays
    r1_rows[i, j] = i + drow1
    r1_cols[i, j] = j + dcol1
    r1_wts[i, j]  = w1
    r2_rows[i, j] = i + drow2
    r2_cols[i, j] = j + dcol2
    r2_wts[i, j]  = w2


@njit(parallel=True)
def _calc_flow_direction_jit(dem, cellsize_x, cellsize_y, nodata):
    """
    Numba-parallel D-infinity flow direction calculation.
    This revised version directly checks the 8 neighbor drops for robustness.
    """
    nrows, ncols = dem.shape
    angles = np.full((nrows, ncols), np.nan, dtype=np.float64)
    r1_rows, r1_cols = np.full((nrows, ncols), -1, dtype=np.int32), np.full((nrows, ncols), -1, dtype=np.int32)
    r1_wts = np.zeros((nrows, ncols), dtype=np.float32)
    r2_rows, r2_cols = np.full((nrows, ncols), -1, dtype=np.int32), np.full((nrows, ncols), -1, dtype=np.int32)
    r2_wts = np.zeros((nrows, ncols), dtype=np.float32)

    for i in prange(1, nrows - 1):
        for j in range(1, ncols - 1):
            z0 = dem[i, j]
            if z0 == nodata or math.isnan(z0):
                continue

            # Find the steepest slope among the 8 neighbors
            max_slope = 0.0
            flow_angle = -1.0

            # Check all 8 neighbors to find the steepest downward slope
            for k in range(8):
                di, dj = nbr_offsets[k]
                ni, nj = i + di, j + dj
                z_neighbor = dem[ni, nj]

                if z_neighbor == nodata or math.isnan(z_neighbor):
                    continue
                
                # Calculate drop over distance (slope)
                dist = math.hypot(dj * cellsize_x, -di * cellsize_y)
                slope = (z0 - z_neighbor) / dist

                if slope > max_slope:
                    max_slope = slope
                    # If flow is along a cardinal/diagonal, angle is exact
                    flow_angle = float(k * 45.0)

            # If a downward slope was found, determine the D-infinity angle
            if max_slope > 0:
                # This part is simplified for clarity, using the steepest facet
                # but could be expanded to a more complex D-infinity calculation if needed.
                slope, angle = _evaluate_facet(dem, cellsize_x, cellsize_y, nodata, i, j, int(flow_angle / 45.0) % 8)
                if slope > 0:
                    angles[i, j] = angle
                else: # Fallback for complex flat areas
                    angles[i, j] = np.nan
            else:
                angles[i, j] = np.nan  # Pit or flat

            # Assign receivers based on the final angle
            _assign_receivers(angles, r1_rows, r1_cols, r1_wts, r2_rows, r2_cols, r2_wts, i, j)

    return angles, (r1_rows, r1_cols, r1_wts), (r2_rows, r2_cols, r2_wts)


def calc_flow_direction(dem, cellsize_x, cellsize_y, nodata):
    '''
    Wrapper for Numba-accelerated D-infinity flow direction.
    '''
    return _calc_flow_direction_jit(dem, cellsize_x, cellsize_y, nodata)
