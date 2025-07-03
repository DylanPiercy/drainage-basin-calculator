import numpy as np
from numba import njit

# @njit
def flow_accumulation(dem, nodata, receivers1_row, receivers1_col, receivers1_weight, receivers2_row, receivers2_col, receivers2_weight):
    """
    Compute flow accumulation for a DEM using D-infinity split-weights.

    Parameters:


    Returns:
        acc         2D array of accumulated flow (each cell starts with 1 unit)
    """

    print("Computing D-infinity flow accumulation...")

    # Dimensions of the DEM
    nrows, ncols = dem.shape

    # Initialize accumulation: each cell contributes 1 unit of flow
    acc = np.ones((nrows, ncols), dtype=np.float64)

    # Flatten the DEM, tagging nodata as very low so they sort last
    flat = dem.ravel().copy()

    # Use a value lower than any real elevation for nodata
    min_e = np.nanmin(np.where(flat != nodata, flat, np.nan))
    flat[flat == nodata] = min_e - 1.0

    # Sort by elevation descending: highest elevations first
    order = np.argsort(flat)[::-1]

    # Route flow from high to low
    for idx in order:
        i = idx // ncols
        j = idx % ncols

        # Skip any nodata cells
        z0 = dem[i, j]
        if z0 == nodata or z0 <= 0.0:
            continue

        # Read downstream receiver indices & weight
        r1_row = receivers1_row[i, j]
        r1_col = receivers1_col[i, j]
        r1_weight = receivers1_weight[i, j]

        r2_row = receivers2_row[i, j]
        r2_col = receivers2_col[i, j]
        r2_weight = receivers2_weight[i, j]

        # Bounds + nodata/ocean checks
        if not (0 <= r1_row < nrows and 0 <= r1_col < ncols):
            continue
        if not (0 <= r2_row < nrows and 0 <= r2_col < ncols):
            continue
        if dem[r1_row, r1_col] == nodata or dem[r1_row, r1_col] <= 0.0:
            continue
        if dem[r2_row, r2_col] == nodata or dem[r2_row, r2_col] <= 0.0:
            continue

        # Accumulate
        acc[r1_row, r1_col] += acc[i, j] * r1_weight
        acc[r2_row, r2_col] += acc[i, j] * r2_weight

    return acc
