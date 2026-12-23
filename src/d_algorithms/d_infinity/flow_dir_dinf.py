"""
flow_dir_dinf.py
~ D-Infinity Flow Direction
This module contains the D-Infinity flow direction algorithm.
"""

import math

import numpy as np
from numba import njit, prange

from utils.constants import nbr_angles, nbr_offsets


@njit
def _compute_dinf_gradient(
    dem: np.ndarray, i: int, j: int, nodata: float, cellsize_x: float, cellsize_y: float
) -> tuple:
    """
    Computes the slope magnitude and direction angle in radians over a 3x3 window.
    """
    # Extract the 3x3 window around the cell (i, j)
    z = dem[i - 1 : i + 2, j - 1 : j + 2]

    # If any value in the window is nodata, mark as self-receiving
    if np.any(np.isnan(z)) or np.any(z == nodata):
        return 0.0, np.nan

    # Find gradient in x and y directions
    zx = ((z[0, 2] + 2 * z[1, 2] + z[2, 2]) - (z[0, 0] + 2 * z[1, 0] + z[2, 0])) / (nbr_offsets.shape[0] * cellsize_x)
    zy = ((z[2, 0] + 2 * z[2, 1] + z[2, 2]) - (z[0, 0] + 2 * z[0, 1] + z[0, 2])) / (nbr_offsets.shape[0] * cellsize_y)

    # Compute the down-slope direction angle in radians
    alpha = math.atan2(zy, zx)

    # Compute slope magnitude
    slope = np.sqrt(zx**2 + zy**2)

    return slope, alpha


@njit
def _map_alpha_to_neighbours(alpha: float) -> tuple:
    """
    Maps the angle alpha to the two nearest neighbour offsets and their weightings.
    """
    # Wrap angles to [-pi, pi)
    wrapped_alpha = (alpha + np.pi) % (2 * np.pi) - np.pi

    # For each neighbour, compute angle to next (clockwise)
    for k in range(nbr_offsets.shape[0]):
        a1 = nbr_angles[k]
        a2 = nbr_angles[(k + 1) % nbr_offsets.shape[0]]

        # Ensure sector runs correctly across -pi/pi boundary
        if a2 < a1:
            a2 += 2 * np.pi
        a = wrapped_alpha
        if a < a1:
            a += 2 * np.pi

        if a1 <= a < a2:
            # Compute weightings for the two neighbours
            total = a2 - a1
            w2 = (a - a1) / total
            w1 = 1 - w2
            idx1 = k
            idx2 = (k + 1) % 8
            return (nbr_offsets[idx1], nbr_offsets[idx2]), (w1, w2)

    # If alpha matches exactly North
    return (nbr_offsets[0], nbr_offsets[1]), (1, 0)


@njit
def _calc_backup_flow(
    z: np.ndarray,
    i: int,
    j: int,
    dem_shape: tuple,
    mask: np.ndarray,
    nodata: float,
    cellsize_x: float,
    cellsize_y: float,
) -> tuple:
    """
    Computes the backup flow direction for a cell (i, j) using the steepest slope method.
    Checks if the cell has any lower neighbours.
    If it has none, it self-receives.
    If it has one, it routes all flow to that neighbour.
    If it has two or more, it splits flow proportionally to the two steepest neighbours.
    """
    # Get the center cell value
    z0 = z[1, 1]

    # Initialise the lower offsets list to empty
    lower_offsets = []
    slopes = []

    for di in range(-1, 2):
        for dj in range(-1, 2):
            if di == 0 and dj == 0:
                continue  # Skip center cell

            # Check if the neighbour is within bounds
            ni, nj = i + di, j + dj
            if (0 <= ni < dem_shape[0]) and (0 <= nj < dem_shape[1]):
                zi = z[1 + di, 1 + dj]

                # Only use neighbor if it's not masked
                if mask[ni, nj] or zi == nodata or np.isnan(zi):
                    continue
                distance = math.hypot(dj * cellsize_x, di * cellsize_y)
                slope = (z0 - zi) / distance
                if slope > 0:
                    lower_offsets.append((di, dj))
                    slopes.append(slope)

    if len(lower_offsets) == 0:
        # No lower neighbours, self-receive
        angle = np.nan
        r1_row, r1_col, w1 = i, j, 1.0
        r2_row, r2_col, w2 = i, j, 0.0  # Dummy receiver

    elif len(lower_offsets) == 1:
        # Only one lower neighbour, route all flow to it
        di, dj = lower_offsets[0]
        angle = (90 - math.atan2(dj, di) * (180.0 / np.pi)) % 360
        r1_row, r1_col, w1 = i + di, j + dj, 1.0
        r2_row, r2_col, w2 = i, j, 0.0  # Dummy receiver

    else:
        # Split flow proportionally to the 2 steepest neighbours
        max1 = -1.0
        max2 = -1.0
        idx1 = -1
        idx2 = -1
        for idx in range(len(slopes)):
            s = slopes[idx]
            if s > max1:
                max2 = max1
                idx2 = idx1
                max1 = s
                idx1 = idx
            elif s > max2:
                max2 = s
                idx2 = idx

        # Get offsets for two steepest slopes
        di1, dj1 = lower_offsets[idx1]
        di2, dj2 = lower_offsets[idx2]
        s1, s2 = slopes[idx1], slopes[idx2]

        # Compute the weights for the two neighbours
        total = s1 + s2
        if total == 0:
            w1 = 0.5
            w2 = 0.5
        else:
            w1 = s1 / total
            w2 = s2 / total

        # Compute the angle between the two neighbours
        mean_di = (di1 + di2) / 2
        mean_dj = (dj1 + dj2) / 2
        calced_angle = (90 - math.atan2(mean_dj, mean_di) * (180.0 / np.pi)) % 360

        # Set the angles and receivers
        angle = calced_angle
        r1_row, r1_col = i + di1, j + dj1
        r2_row, r2_col = i + di2, j + dj2

    return angle, (r1_row, r1_col, w1), (r2_row, r2_col, w2)


@njit(parallel=True)
def _calc_flow_direction_dinf_parallel(
    dem: np.ndarray, mask: np.ndarray, nodata: float, cellsize_x: np.ndarray, cellsize_y: np.ndarray
) -> tuple:
    """
    Full D-Infinity flow direction with an uphill sanity check.
    Computes direction angle and receivers, overriding D-inf result if it points uphill.
    """
    # Dimensions of the DEM
    nrows, ncols = dem.shape

    # Initialize output arrays
    angles = np.full((nrows, ncols), nodata, dtype=np.float64)  # flow direction angles
    r1_rows = np.full((nrows, ncols), -1, dtype=np.int32)  # primary receiver rows
    r1_cols = np.full((nrows, ncols), -1, dtype=np.int32)  # primary receiver columns
    r1_wts = np.zeros((nrows, ncols), dtype=np.float32)  # primary receiver weights
    r2_rows = np.full((nrows, ncols), -1, dtype=np.int32)  # secondary receiver rows
    r2_cols = np.full((nrows, ncols), -1, dtype=np.int32)  # secondary receiver columns
    r2_wts = np.zeros((nrows, ncols), dtype=np.float32)  # secondary receiver weights

    # Iterate over interior cells (skips borders as they don't have 3x3 neighbours)
    for i in prange(1, nrows - 1):
        for j in range(1, ncols - 1):
            # Skip nodata cells
            z0 = dem[i, j]
            if z0 == nodata or math.isnan(z0):
                continue

            # Compute slope magnitude and angle in radians
            slope, alpha = _compute_dinf_gradient(dem, i, j, nodata, cellsize_x[i], cellsize_y[i])

            # Set the backup to be used by default
            use_backup = True

            if slope > 0.0 or not math.isnan(alpha):
                # Convert radians alpha to degrees
                angle = (90 - alpha * (180.0 / np.pi)) % 360

                # Get the two receivers and their weights
                rec_offsets, rec_weights = _map_alpha_to_neighbours(alpha)

                r1, r2 = (i + rec_offsets[0][0], j + rec_offsets[0][1]), (i + rec_offsets[1][0], j + rec_offsets[1][1])
                w1, w2 = rec_weights[0], rec_weights[1]

                # Ensure that receivers are not uphill
                r1_is_uphill = dem[r1[0], r1[1]] > z0
                r2_is_uphill = dem[r2[0], r2[1]] > z0

                if not r1_is_uphill and not r2_is_uphill:
                    # Both receivers are valid. Use D-infinity split.
                    use_backup = False
                    angles[i, j] = angle
                    r1_rows[i, j], r1_cols[i, j], r1_wts[i, j] = r1[0], r1[1], w1
                    r2_rows[i, j], r2_cols[i, j], r2_wts[i, j] = r2[0], r2[1], w2

                elif not r1_is_uphill and r2_is_uphill:
                    # Only r1 is valid. Route all flow to r1.
                    use_backup = False
                    angles[i, j] = angle
                    r1_rows[i, j], r1_cols[i, j], r1_wts[i, j] = r1[0], r1[1], 1.0
                    r2_rows[i, j], r2_cols[i, j], r2_wts[i, j] = i, j, 0.0  # Dummy receiver

                elif r1_is_uphill and not r2_is_uphill:
                    # Only r2 is valid. Route all flow to r2.
                    use_backup = False
                    angles[i, j] = angle
                    r1_rows[i, j], r1_cols[i, j], r1_wts[i, j] = r2[0], r2[1], 1.0
                    r2_rows[i, j], r2_cols[i, j], r2_wts[i, j] = i, j, 0.0  # Dummy receiver

            if use_backup:
                # Extract the 3x3 window around the cell (i, j)
                z = dem[i - 1 : i + 2, j - 1 : j + 2]

                # Use the backup flow direction calculation
                angle, (r1_row, r1_col, w1), (r2_row, r2_col, w2) = _calc_backup_flow(
                    z, i, j, dem.shape, mask, nodata, cellsize_x[i], cellsize_y[i]
                )

                # Set the angle and receivers
                angles[i, j] = angle
                r1_rows[i, j], r1_cols[i, j], r1_wts[i, j] = r1_row, r1_col, w1
                r2_rows[i, j], r2_cols[i, j], r2_wts[i, j] = r2_row, r2_col, w2

    return angles, (r1_rows, r1_cols, r1_wts), (r2_rows, r2_cols, r2_wts)


def calc_flow_direction_dinf(
    dem: np.ndarray, mask: np.ndarray, nodata: float, cellsize_x: float | np.ndarray, cellsize_y: float | np.ndarray
) -> tuple:
    """
    Wrapper function for Numba accelerated D-Infinity flow direction algorithm.
    """
    # Accept constant dimensions as well as per-row dimensions (in metres).
    widths = np.broadcast_to(np.asarray(cellsize_x, dtype=np.float64), (dem.shape[0],))
    heights = np.broadcast_to(np.asarray(cellsize_y, dtype=np.float64), (dem.shape[0],))
    return _calc_flow_direction_dinf_parallel(dem, mask, nodata, widths, heights)
