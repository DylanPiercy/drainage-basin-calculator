import numpy as np
from numba import njit

@njit
def flow_accumulation(dem, nodata, lower_i, lower_j, upper_i, upper_j, w_low, w_up):
    nrows, ncols = dem.shape
    acc = np.ones((nrows, ncols), dtype=np.float64)
    # flatten and replace nodata with high value
    flat = dem.ravel().copy()
    max_e = np.nanmax(np.where(flat!=nodata, flat, np.nan))
    for idx in range(flat.shape[0]):
        if flat[idx] == nodata:
            flat[idx] = max_e + 1.0
    order = np.argsort(flat)

    for idx in order:
        i = idx // ncols
        j = idx % ncols
        if dem[i, j] == nodata:
            continue
        li, lj = lower_i[i, j], lower_j[i, j]
        ui, uj = upper_i[i, j], upper_j[i, j]
        acc[li, lj] += acc[i, j] * w_low[i, j]
        acc[ui, uj] += acc[i, j] * w_up[i, j]
    return acc