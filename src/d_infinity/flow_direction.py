import numpy as np
import math
from numba import njit, prange
# from utils.geo_utils import neighbour_offsets

neighbour_offsets = np.array([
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
def compute_plane_gradient(elev_center, dx1, dy1, elev1, dx2, dy2, elev2):
    """
    Finds the gradient of the plane in the x and y direction from the centre point to two specified neighbour points.

    Returns:
        slope_x: Gradient in the x direction
        slope_y: Gradient in the y direction
    """
    det = dx1 * dy2 - dx2 * dy1
    if det == 0.0:
        # Degenerate triangle; no well-defined slope
        return 0.0, 0.0

    dz1 = elev1 - elev_center
    dz2 = elev2 - elev_center

    slope_x = (dy2 * dz1 - dy1 * dz2) / det
    slope_y = (-dx2 * dz1 + dx1 * dz2) / det

    return slope_x, slope_y

@njit(parallel=True)
def d_infinity_flow_direction(dem, cellsize_x, cellsize_y, nodata_value):
    """
    Computes the D-infinity flow direction for each cell in a DEM.

    Parameters:
        dem (2D array): Elevation values.
        cellsize_x (float): Horizontal cell size.
        cellsize_y (float): Vertical cell size.
        nodata_value (scalar): Value representing no data.

    Returns:

    """

    # print("Computing D-infinity flow direction...") 

    nrows, ncols = dem.shape

    # Initialise flow angle array
    flow_angles = np.zeros((nrows, ncols), dtype=np.float64)

    # Create object arrays to hold receiver tuples
    # receivers1 = np.empty((nrows, ncols), dtype=object)
    # receivers2 = np.empty((nrows, ncols), dtype=object)

    receivers1_row = np.empty((nrows,ncols), dtype=np.int32)
    receivers1_col = np.empty((nrows,ncols), dtype=np.int32)
    receivers1_weight = np.empty((nrows,ncols), dtype=np.float64)

    receivers2_row = np.empty((nrows,ncols), dtype=np.int32)
    receivers2_col = np.empty((nrows,ncols), dtype=np.int32)
    receivers2_weight = np.empty((nrows,ncols), dtype=np.float64)



    # Iterate over interior cells only (skips borders as they don't have 3x3 neighbours)
    # TODO: Include border cells and get neighbours from the next DEM
    for row in prange(1, nrows - 1):
        for col in range(1, ncols - 1):
            elev_center = dem[row, col]

            # Skip nodata cells
            if elev_center == nodata_value:
                continue

            max_slope = 0.0
            max_angle = 0.0
            best_facet = 0

            # Examine each triangular facet (8 facets per cell)
            for facet in range(neighbour_offsets.shape[0]):
                drow1, dcol1 = neighbour_offsets[facet]
                drow2, dcol2 = neighbour_offsets[(facet + 1) % neighbour_offsets.shape[0]]

                elev1 = dem[row + drow1, col + dcol1]
                elev2 = dem[row + drow2, col + dcol2]
                if elev1 == nodata_value or elev2 == nodata_value:
                    continue

                dx1 = dcol1 * cellsize_x
                dy1 = drow1 * cellsize_y
                dx2 = dcol2 * cellsize_x
                dy2 = drow2 * cellsize_y

                slope_x, slope_y = compute_plane_gradient(
                    elev_center, dx1, dy1, elev1, dx2, dy2, elev2
                )
                slope_magnitude = math.hypot(slope_x, slope_y)

                if slope_magnitude > max_slope:
                    max_slope = slope_magnitude

                    # Convert gradient (slope_x, slope_y) to compass azimuth
                    max_angle = (90.0 - math.degrees(math.atan2(slope_y, slope_x))) % 360.0
                    best_facet = facet

            # If a valid downward facet identified, store the flow direction and receivers
            if max_slope > 0.0:
                flow_angles[row, col] = max_angle

                # Compute receiver indices and weights
                r1_row, r1_col, r1_w, r2_row, r2_col, r2_w = compute_receivers(
                    max_angle, best_facet, row, col
                )
                receivers1_row[row, col]    = r1_row
                receivers1_col[row, col]    = r1_col
                receivers1_weight[row, col] = r1_w
                receivers2_row[row, col]    = r2_row
                receivers2_col[row, col]    = r2_col
                receivers2_weight[row, col] = r2_w

    return (
        flow_angles, 
        receivers1_row, receivers1_col, receivers1_weight, 
        receivers2_row, receivers2_col, receivers2_weight
    )


# Helper to compute receiver indices and split weights
# based on flow angle and the best facet index.
@njit
def compute_receivers(angle, facet, row, col):
    # Determine the two neighbour indices bounding the angle
    r1 = facet
    r2 = (facet + 1) % neighbour_offsets.shape[0]
    drow1, dcol1 = neighbour_offsets[r1]
    drow2, dcol2 = neighbour_offsets[r2]

    # Compute split weight within the 45° sector
    sector_fraction = (angle % 45.0) / 45.0
    r1_w = 1.0 - sector_fraction
    r2_w = sector_fraction

    r1_row = row + drow1
    r1_col = col + dcol1
    r2_row = row + drow2
    r2_col = col + dcol2
    return r1_row, r1_col, r1_w, r2_row, r2_col, r2_w
