import numpy as np
import math
from numba import njit, prange


# Offsets to the eight neighboring cells relative to a central cell,
# ordered clockwise starting from North (0°).
# Each tuple is (drow, dcol).
nbr_offsets = np.array([
    (-1,  0),  # North
    (-1, +1),  # Northeast
    ( 0, +1),  # East
    (+1, +1),  # Southeast
    (+1,  0),  # South
    (+1, -1),  # Southwest
    ( 0, -1),  # West
    (-1, -1)   # Northwest
], dtype=np.int64)


@njit
def compute_plane_gradient(z0, x1, y1, z1, x2, y2, z2):
    """
    Given three points on a plane: (0,0,z0), (x1,y1,z1), (x2,y2,z2),
    solve for the plane coefficients p and q in z = p*x + q*y + c.
    Returns gradients p (∂z/∂x) and q (∂z/∂y).
    """
    # Determinant of the 2×2 matrix [[x1, y1], [x2, y2]]
    det = x1 * y2 - x2 * y1
    if det == 0.0:
        # Points are collinear or repeated; no defined slope
        return 0.0, 0.0

    # Differences in elevation from the central point
    dz1 = z1 - z0
    dz2 = z2 - z0

    # Solve linear system for p and q
    p = ( y2 * dz1 - y1 * dz2 ) / det  # ∂z/∂x component
    q = (-x2 * dz1 + x1 * dz2 ) / det  # ∂z/∂y component
    return p, q


@njit(parallel=True)
def d_infinity_flow_direction(dem, cellsize_x, cellsize_y, nodata):
    """
    Compute D-infinity flow directions for each cell in a DEM.

    Parameters:
      dem          2D numpy array of elevations
      cellsize_x   east-west pixel resolution (map units)
      cellsize_y   north-south pixel resolution (map units)
      nodata       value indicating missing data in dem

    Returns tuple of 7 arrays:
      flow_angle   continuous flow direction in degrees (0 = North, clockwise)
      lower_i,j    indices of the "lower" neighbor for flow split
      upper_i,j    indices of the "upper" neighbor for flow split
      weight_lower split proportion toward the lower neighbor
      weight_upper split proportion toward the upper neighbor

    Uses Tarboton (1997) D-infinity algorithm:
      - Fits a plane across each triangular facet formed by center+two adjacent neighbors
      - Picks the facet with the steepest downward slope
      - Records a continuous flow angle and splits flow to the two bounding neighbors
    """
    nrows, ncols = dem.shape

    # Initialize output arrays
    flow_angle   = np.full((nrows, ncols), np.nan,        dtype=np.float64)
    lower_i      = np.full((nrows, ncols), -1,           dtype=np.int64)
    lower_j      = np.full((nrows, ncols), -1,           dtype=np.int64)
    upper_i      = np.full((nrows, ncols), -1,           dtype=np.int64)
    upper_j      = np.full((nrows, ncols), -1,           dtype=np.int64)
    weight_lower = np.zeros((nrows, ncols),              dtype=np.float64)
    weight_upper = np.zeros((nrows, ncols),              dtype=np.float64)

    # Process interior cells in parallel; skip the outermost border
    for i in prange(1, nrows - 1):
        for j in range(1, ncols - 1):
            z0 = dem[i, j]
            # Skip cells that are nodata
            if z0 == nodata:
                continue

            # Track the steepest slope & corresponding facet index
            best_slope = 0.0
            best_angle = 0.0
            best_k     = 0

            # Loop over each triangular facet (neighbor k and k+1)
            for k in range(nbr_offsets.shape[0]):
                di1, dj1 = nbr_offsets[k]
                di2, dj2 = nbr_offsets[(k + 1) % nbr_offsets.shape[0]]

                # Elevations at the two neighboring points
                z1 = dem[i + di1, j + dj1]
                z2 = dem[i + di2, j + dj2]
                # Skip if any is nodata
                if z1 == nodata or z2 == nodata:
                    continue

                # Convert neighbor offsets to map distances
                x1 = dj1 * cellsize_x
                y1 = di1 * cellsize_y
                x2 = dj2 * cellsize_x
                y2 = di2 * cellsize_y

                # Compute plane gradient for this facet
                p, q = compute_plane_gradient(z0, x1, y1, z1, x2, y2, z2)
                slope = math.hypot(p, q)  # magnitude of the gradient

                # Update if this facet is steeper
                if slope > best_slope:
                    best_slope = slope
                    # Convert gradient vector (p, q) to compass azimuth
                    # arctan2(q,p) gives angle from +x axis CCW; adjust to 0=N CW
                    best_angle = (90.0 - (math.degrees(math.atan2(q, p)))) % 360.0
                    best_k     = k

            # If a valid downslope was found, record results
            if best_slope > 0.0:
                flow_angle[i, j] = best_angle

                # Determine the two discrete neighbors that straddle best_angle
                low_idx = best_k
                up_idx  = (best_k + 1) % nbr_offsets.shape[0]
                di_low, dj_low = nbr_offsets[low_idx]
                di_up,  dj_up  = nbr_offsets[up_idx]

                # Compute integer indices of receiver cells
                lower_i[i, j] = i + di_low
                lower_j[i, j] = j + dj_low
                upper_i[i, j] = i + di_up
                upper_j[i, j] = j + dj_up

                # Split weights based on where the angle falls within the 45° sector
                # delta = fractional distance between low_idx*45° and angle
                delta = (best_angle % 45.0) / 45.0
                weight_lower[i, j] = 1.0 - delta
                weight_upper[i, j] = delta

    return (flow_angle,
            lower_i, lower_j,
            upper_i, upper_j,
            weight_lower, weight_upper)