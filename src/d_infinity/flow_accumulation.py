import numpy as np
from numba import njit

@njit
def flow_accumulation(dem, nodata, lower_i, lower_j, upper_i, upper_j, w_low, w_up):
    """
    Compute flow accumulation for a DEM using D-infinity split-weights.

    Parameters:
        dem       2D array of elevations
        nodata    value representing missing data in dem
        lower_i, lower_j  arrays of downstream row/col for the "lower" receiver
        upper_i, upper_j  arrays of downstream row/col for the "upper" receiver
        w_low, w_up        split weights toward each receiver

    Returns:
        acc       2D array of accumulated flow (each cell starts with 1 unit)
    """

    # Dimensions of the DEM
    nrows, ncols = dem.shape

    # Initialize accumulation: each cell contributes 1 unit of flow (e.g., rainfall)
    acc = np.ones((nrows, ncols), dtype=np.float64)

    # Flatten the DEM, tagging nodata as very low so they sort last
    flat = dem.ravel().copy()

    # Use a value lower than any real elevation for nodata
    min_e = np.nanmin(np.where(flat != nodata, flat, np.nan))
    for idx in range(flat.shape[0]):
        if flat[idx] == nodata:
            flat[idx] = min_e - 1.0

    # Sort by elevation descending: highest elevations first
    order = np.argsort(flat)[::-1]

    # Route flow from high to low
    for idx in order:
        i = idx // ncols
        j = idx % ncols

        # Skip any nodata cells
        z0 = dem[i, j]
        if z0 == nodata or z0 <= 0:
            continue

        # Get the two downstream receivers and their split weights
        li, lj = lower_i[i, j], lower_j[i, j]
        ui, uj = upper_i[i, j], upper_j[i, j]

        # Skip pushing into ocean or out-of-bounds
        if not (0 <= li < nrows and 0 <= lj < ncols): continue
        if not (0 <= ui < nrows and 0 <= uj < ncols): continue
        if dem[li, lj] == nodata or dem[li, lj] <= 0.0: continue
        if dem[ui, uj] == nodata or dem[ui, uj] <= 0.0: continue

        # Accumulate flow
        acc[li, lj] += acc[i, j] * w_low[i, j]
        acc[ui, uj] += acc[i, j] * w_up[i, j]

    return acc
