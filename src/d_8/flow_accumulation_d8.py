import numpy as np

def calc_flow_accumulation(dem, nodata, r_rows, r_cols):
    """
    Compute D8 flow accumulation by topological order.
    Each cell starts with 1,
    then adds its flow entirely to its single receiver.
    """
    nrows, ncols = dem.shape
    # initialize accumulations
    acc = np.ones((nrows, ncols), dtype=np.float64)
    acc[dem == nodata] = 0.0

    # flatten valid cells
    valid = np.nonzero(dem.ravel() != nodata)[0]
    elev = dem.ravel()
    # sort indices by descending elevation
    order = valid[np.argsort(-elev[valid])]

    # propagate flow
    for idx in order:
        i = int(idx // ncols)
        j = int(idx % ncols)
        # downstream receiver
        ri = int(r_rows[i, j])
        rj = int(r_cols[i, j])
        if 0 <= ri < nrows and 0 <= rj < ncols:
            acc[ri, rj] += acc[i, j]
    return acc
