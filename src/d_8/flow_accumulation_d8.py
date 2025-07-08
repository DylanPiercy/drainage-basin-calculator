import numpy as np

def calc_flow_accumulation(dem, nodata, r_rows, r_cols):
    """
    Compute D8 flow accumulation by topological order.
    Each cell starts with 1, then adds its flow entirely to its single receiver.
    """
    # Dimensions of the DEM
    nrows, ncols = dem.shape

    # Initialize accumulations
    acc = np.ones((nrows, ncols), dtype=np.float64)

    # Set nodata cells to zero accumulation
    if nodata is not None:
        acc[dem == nodata] = 0.0

    # Flatten valid cells into a 1D array
    valid = np.nonzero(dem.ravel() != nodata)[0]
    elev = dem.ravel()

    # Sort indices by descending elevation
    order = valid[np.argsort(-elev[valid])]

    # Propagate flow
    for idx in order:
        i = int(idx // ncols)
        j = int(idx % ncols)

        # Downstream receiver
        ri = int(r_rows[i, j])
        rj = int(r_cols[i, j])

        # If the receiver is within bounds, add the flow
        if 0 <= ri < nrows and 0 <= rj < ncols:
            acc[ri, rj] += acc[i, j]

    return acc
