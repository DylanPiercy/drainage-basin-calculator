"""
flow_dir_dinf.py
~ D-Infinity Flow Direction
This module contains the D-Infinity flow direction algorithm.
"""
import math
import numpy as np

from numba import njit, prange

from utils.constants import nbr_offsets

@njit
def compute_dinf_gradient(dem: np.ndarray, i: int, j: int, nodata: float, cellsize_x: float, cellsize_y: float) -> tuple:
    """
    Computes the gradient (slope and direction angle) using Horn's method over a 3x3 window.
    """
    z = dem[i-1:i+2, j-1:j+2]

    # If any value in the window is nodata, mark as flat
    if np.any(np.isnan(z)) or np.any(z == nodata):
        return 0.0, np.nan

    # Horn’s method: gradient in x and y
    dzdx = ((z[0,2] + 2*z[1,2] + z[2,2]) - (z[0,0] + 2*z[1,0] + z[2,0])) / (nbr_offsets.shape[0] * cellsize_x)
    dzdy = ((z[2,0] + 2*z[2,1] + z[2,2]) - (z[0,0] + 2*z[0,1] + z[0,2])) / (nbr_offsets.shape[0] * cellsize_y)

    # Compute slope magnitude
    slope = math.hypot(dzdx, dzdy)
    if slope == 0.0:
        return 0.0, np.nan

    theta_rad = math.atan2(-dzdy, -dzdx)
    theta_deg = (math.degrees(theta_rad) + 360) % 360

    return slope, theta_deg


@njit
def get_dinf_receivers(i: int, j: int, angle: float) -> tuple:
    """
    Determines the two receiver neighbours and weights based on flow angle.
    Returns:
        - primary (row, col), weight
        - secondary (row, col), weight
    """
    # Convert angle to clockwise from north, 0–359
    sector = angle / 45.0
    facet = int(sector) % 8
    frac = sector - facet

    drow1, dcol1 = nbr_offsets[facet]
    drow2, dcol2 = nbr_offsets[(facet + 1) % 8]

    r1 = (i + drow1, j + dcol1)
    r2 = (i + drow2, j + dcol2)
    w1 = 1.0 - frac
    w2 = frac

    return r1, w1, r2, w2


@njit(parallel=True)
def calc_flow_direction_dinf(dem: np.ndarray, nodata: float, cellsize_x: float, cellsize_y: float) -> tuple:
    """
    Full D-Infinity flow direction with an uphill sanity check.
    Computes direction angle and receivers, overriding D-inf result if it points uphill.
    """
    nrows, ncols = dem.shape

    angles = np.full((nrows, ncols), np.nan, dtype=np.float64)
    r1_rows = np.full((nrows, ncols), -1, dtype=np.int32)
    r1_cols = np.full((nrows, ncols), -1, dtype=np.int32)
    r1_wts  = np.zeros((nrows, ncols), dtype=np.float32)
    r2_rows = np.full((nrows, ncols), -1, dtype=np.int32)
    r2_cols = np.full((nrows, ncols), -1, dtype=np.int32)
    r2_wts  = np.zeros((nrows, ncols), dtype=np.float32)

    for i in prange(1, nrows - 1):
        for j in range(1, ncols - 1):
            z0 = dem[i, j]
            if z0 == nodata or math.isnan(z0):
                continue

            slope, angle = compute_dinf_gradient(dem, i, j, nodata, cellsize_x, cellsize_y)
            
            use_d8_escape = True

            if slope > 0 and not math.isnan(angle):
                (r1, w1, r2, w2) = get_dinf_receivers(i, j, angle)

                z_r1_safe = dem[r1[0], r1[1]] if 0 <= r1[0] < nrows and 0 <= r1[1] < ncols else nodata
                z_r2_safe = dem[r2[0], r2[1]] if 0 <= r2[0] < nrows and 0 <= r2[1] < ncols else nodata

                r1_is_uphill = z_r1_safe > z0 if z_r1_safe != nodata else True
                r2_is_uphill = z_r2_safe > z0 if z_r2_safe != nodata else True

                if not r1_is_uphill and not r2_is_uphill:
                    # Both receivers are valid. Use D-infinity split.
                    angles[i, j], use_d8_escape = angle, False
                    r1_rows[i, j], r1_cols[i, j], r1_wts[i, j] = r1[0], r1[1], w1
                    r2_rows[i, j], r2_cols[i, j], r2_wts[i, j] = r2[0], r2[1], w2

                elif not r1_is_uphill and r2_is_uphill:
                    # Only r1 is valid. Route all flow to r1.
                    angles[i, j], use_d8_escape = angle, False
                    r1_rows[i, j], r1_cols[i, j], r1_wts[i, j] = r1[0], r1[1], 1.0
                    r2_rows[i, j], r2_cols[i, j], r2_wts[i, j] = i, j, 0.0  # Dummy receiver

                elif r1_is_uphill and not r2_is_uphill:
                    # Only r2 is valid. Route all flow to r2.
                    angles[i, j], use_d8_escape = angle, False
                    r1_rows[i, j], r1_cols[i, j], r1_wts[i, j] = r2[0], r2[1], 1.0
                    r2_rows[i, j], r2_cols[i, j], r2_wts[i, j] = i, j, 0.0  # Dummy receiver

            # If both receivers are uphill, use D8 escape to find a path to a lower neighbour
            if use_d8_escape:
                # Only allow flow to strictly lower neighbours
                max_drop = -np.inf
                best_ni, best_nj = -1, -1
                for drow, dcol in nbr_offsets:
                    ni, nj = i + drow, j + dcol
                    if 0 <= ni < nrows and 0 <= nj < ncols:
                        z_neighbour = dem[ni, nj]
                        if not math.isnan(z_neighbour) and z_neighbour != nodata:
                            drop = z0 - z_neighbour
                            if drop > max_drop:  # Only strictly lower
                                max_drop = drop
                                best_ni, best_nj = ni, nj

                if max_drop > 0 and best_ni != -1:
                    # Only assign if there is a strictly lower neighbour
                    r1_rows[i, j], r1_cols[i, j], r1_wts[i, j] = best_ni, best_nj, 1.0
                else:
                    # True pit/flat, self-receive as last resort
                    r1_rows[i, j], r1_cols[i, j] = i, j
                    r1_wts[i, j] = 1.0

    return angles, (r1_rows, r1_cols, r1_wts), (r2_rows, r2_cols, r2_wts)
