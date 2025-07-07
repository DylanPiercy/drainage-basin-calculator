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
    acc[dem == nodata] = 0.0  # Set nodata cells to zero accumulation

    # Flatten the DEM getting valid, non‐nodata cells 
    flat = np.nonzero(dem.ravel() != nodata)[0]

    # Use a value lower than any real elevation for nodata
    min_e = np.nanmin(np.where(flat != nodata, flat, np.nan))
    flat[flat == nodata] = min_e - 1.0

    # Sort by elevation descending: highest elevations first
    elev_flat = dem.ravel()
    order = flat[np.argsort(-elev_flat[flat])]

    # Propagate flows in order
    for idx in order:
        i, j = divmod(int(idx), ncols)
        # Primary
        rr, cc, w = int(r1_rows[i,j]), int(r1_cols[i,j]), r1_wts[i,j]
        if 0 <= rr < nrows and 0 <= cc < ncols:
            acc[rr,cc] += acc[i,j] * w
        # Secondary
        rr2, cc2, w2 = int(r2_rows[i,j]), int(r2_cols[i,j]), r2_wts[i,j]
        if 0 <= rr2 < nrows and 0 <= cc2 < ncols:
            acc[rr2,cc2] += acc[i,j] * w2

    return acc
