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

    # Flatten the DEM to 1D and replace nodata with a very high elevation so that no real cell will be processed after nodata cells in elevation order.
    flat = dem.ravel().copy()

    # Compute the maximum valid elevation (ignore nodata)
    max_e = np.nanmax(np.where(flat != nodata, flat, np.nan))
    
    # Replace nodata entries with max_e + 1, ensuring they sort last
    for idx in range(flat.shape[0]):
        if flat[idx] == nodata:
            flat[idx] = max_e + 1.0

    # Obtain the processing order: lowest elevation first - creating a topological ordering so that upstream cells accumulate.
    order = np.argsort(flat)

    # Loop through cells in ascending elevation order
    for idx in order:
        # Convert 1D index back to 2D coordinates
        i = idx // ncols
        j = idx % ncols

        # Skip any nodata cells
        if dem[i, j] == nodata:
            continue

        # Get the two downstream receivers and their split weights
        li, lj = lower_i[i, j], lower_j[i, j]
        ui, uj = upper_i[i, j], upper_j[i, j]

        # Accumulate flow: push current cell's accumulated flow multiplied by split weights to each downstream neighbor.
        acc[li, lj] += acc[i, j] * w_low[i, j]
        acc[ui, uj] += acc[i, j] * w_up[i, j]

    return acc
