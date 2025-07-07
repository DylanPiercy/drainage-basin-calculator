import numpy as np
from numba import njit

# @njit
def calc_flow_accumulation(dem, nodata, recs1, recs2):
    """
    Compute flow accumulation for a DEM using D-infinity split-weights.
    """

    # Unpack receiver arrays
    r1_rows, r1_cols, r1_wts = recs1
    r2_rows, r2_cols, r2_wts = recs2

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
        r1_row = r1_rows[i, j]
        r1_col = r1_cols[i, j]
        r1_weight = r1_wts[i, j]

        r2_row = r2_rows[i, j]
        r2_col = r2_cols[i, j]
        r2_weight = r2_wts[i, j]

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
