import numpy as np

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

    # Get the 1D indices of all valid, non-nodata cells
    elev_flat = dem.ravel()
    valid_indices = np.nonzero(elev_flat != nodata)[0]

    # Sort indices by elevation descending: highest elevations first
    order = valid_indices[np.argsort(-elev_flat[valid_indices])]

    # Propagate flows in order
    for idx in order:
        i, j = divmod(int(idx), ncols)
        current_acc = acc[i, j]

        # Skip if there's no flow to propagate
        if current_acc == 0:
            continue

        # Primary receiver
        rr, cc, w = int(r1_rows[i,j]), int(r1_cols[i,j]), r1_wts[i,j]
        # Only add flow if the receiver is a different cell
        if (rr != i or cc != j) and (0 <= rr < nrows and 0 <= cc < ncols):
            acc[rr,cc] += current_acc * w

        # Secondary receiver
        rr2, cc2, w2 = int(r2_rows[i,j]), int(r2_cols[i,j]), r2_wts[i,j]
        # Only add flow if the receiver is a different cell
        if (rr2 != i or cc2 != j) and (0 <= rr2 < nrows and 0 <= cc2 < ncols):
            acc[rr2,cc2] += current_acc * w2

    return acc
