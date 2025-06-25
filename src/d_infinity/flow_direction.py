import numpy as np
import math
from numba import njit, prange

# neighbor offsets as a NumPy array (8×2), clockwise from North
nbr_offsets = np.array([
    (-1,  0),  # N
    (-1, +1),  # NE
    ( 0, +1),  # E
    (+1, +1),  # SE
    (+1,  0),  # S
    (+1, -1),  # SW
    ( 0, -1),  # W
    (-1, -1)   # NW
], dtype=np.int64)

@njit
def compute_plane_gradient(z0, x1, y1, z1, x2, y2, z2):
    """
    Compute the gradient (p, q) of the plane defined by
    points (0,0,z0), (x1,y1,z1), (x2,y2,z2).
    """
    det = x1 * y2 - x2 * y1
    if det == 0.0:
        return 0.0, 0.0
    dz1 = z1 - z0
    dz2 = z2 - z0
    p = ( y2 * dz1 - y1 * dz2 ) / det
    q = (-x2 * dz1 + x1 * dz2 ) / det
    return p, q

@njit(parallel=True)
def d_infinity_flow_direction(dem, cellsize_x, cellsize_y, nodata):
    """
    Compute D-infinity flow-direction angles and split-weights.
    Returns:
      flow_angle, lower_i, lower_j, upper_i, upper_j,
      weight_lower, weight_upper
    """
    nrows, ncols = dem.shape
    flow_angle   = np.full((nrows, ncols), np.nan, dtype=np.float64)
    lower_i      = np.full((nrows, ncols), -1,   dtype=np.int64)
    lower_j      = np.full((nrows, ncols), -1,   dtype=np.int64)
    upper_i      = np.full((nrows, ncols), -1,   dtype=np.int64)
    upper_j      = np.full((nrows, ncols), -1,   dtype=np.int64)
    weight_lower = np.zeros((nrows, ncols), dtype=np.float64)
    weight_upper = np.zeros((nrows, ncols), dtype=np.float64)

    # Loop over interior cells in parallel
    for i in prange(1, nrows-1):
        for j in range(1, ncols-1):
            z0 = dem[i, j]
            if z0 == nodata:
                continue

            best_slope = 0.0
            best_angle = 0.0
            best_k     = 0

            # Evaluate each of the 8 triangular facets
            for k in range(nbr_offsets.shape[0]):
                di1, dj1 = nbr_offsets[k]
                di2, dj2 = nbr_offsets[(k+1) % nbr_offsets.shape[0]]
                z1 = dem[i + di1, j + dj1]
                z2 = dem[i + di2, j + dj2]
                if z1 == nodata or z2 == nodata:
                    continue

                x1 = dj1 * cellsize_x
                y1 = di1 * cellsize_y
                x2 = dj2 * cellsize_x
                y2 = di2 * cellsize_y

                p, q = compute_plane_gradient(z0, x1, y1, z1, x2, y2, z2)
                slope = math.hypot(p, q)

                if slope > best_slope:
                    best_slope = slope
                    # azimuth (0 = North, clockwise)
                    best_angle = (90.0 - (math.atan2(q, p) * 180.0 / math.pi)) % 360.0
                    best_k = k

            if best_slope > 0.0:
                flow_angle[i, j] = best_angle

                low_idx = best_k
                up_idx  = (best_k + 1) % nbr_offsets.shape[0]
                di_low, dj_low = nbr_offsets[low_idx]
                di_up,  dj_up  = nbr_offsets[up_idx]

                lower_i[i, j] = i + di_low
                lower_j[i, j] = j + dj_low
                upper_i[i, j] = i + di_up
                upper_j[i, j] = j + dj_up

                # split weights by fractional part of 45°
                delta = (best_angle % 45.0) / 45.0
                weight_lower[i, j] = 1.0 - delta
                weight_upper[i, j] = delta

    return flow_angle, lower_i, lower_j, upper_i, upper_j, weight_lower, weight_upper
