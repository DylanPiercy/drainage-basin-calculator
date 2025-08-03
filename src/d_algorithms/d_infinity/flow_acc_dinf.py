"""
flow_acc_dinf.py
~ D-Infinity Flow Accumulation
This module contains the D-Infinity flow accumulation algorithm.
"""
import numpy as np

from collections import deque


def calc_flow_accumulation_dinf(dem: np.ndarray, mask: np.ndarray, nodata: float,
                        recs1: tuple, recs2: tuple) -> np.ndarray:
    """
    Compute D-Infinity flow accumulation by topological order.
    Each cell starts with 1 unit of flow, then adds its flow to 2 neighbours based on its split-weights.
    """
    # Unpack receiver arrays
    r1_rows, r1_cols, r1_wts = recs1
    r2_rows, r2_cols, r2_wts = recs2

    # Dimensions of the DEM
    nrows, ncols = dem.shape

    # Initialize accumulation to nodata everywhere
    acc = np.full((nrows, ncols), nodata, dtype=np.float64)

    # Set valid (non-nodata) cells to 1.0
    acc[~mask] = 1.0

    # Count inflows for each cell, ONLY if the flow weight is > 0
    inflow_count = np.zeros((nrows, ncols), dtype=np.int32)
    for i in range(nrows):
        for j in range(ncols):
            if mask[i, j]:
                continue

            # Check primary receiver
            if r1_wts[i, j] > 0:
                ri, rj = r1_rows[i, j], r1_cols[i, j]
                # Check to ignore self-loops and ensure valid receiver
                if (ri, rj) != (i, j) and 0 <= ri < nrows and 0 <= rj < ncols and not mask[ri, rj]:
                    inflow_count[ri, rj] += 1
            
            # Check secondary receiver
            if r2_wts[i, j] > 0:
                ri, rj = r2_rows[i, j], r2_cols[i, j]
                # Check to ignore self-loops and ensure valid receiver
                if (ri, rj) != (i, j) and 0 <= ri < nrows and 0 <= rj < ncols and not mask[ri, rj]:
                    inflow_count[ri, rj] += 1

    # Initialize queue with cells that have no inflow (sources)
    queue = deque()
    for i in range(nrows):
        for j in range(ncols):
            if not mask[i, j] and inflow_count[i, j] == 0:
                queue.append((i, j))

    # Propagate flow downstream in topological order
    while queue:
        i, j = queue.popleft()
        flow = acc[i, j]

        # Distribute flow to both potential receivers based on their weights
        for (ri, rj, w) in [(r1_rows[i, j], r1_cols[i, j], r1_wts[i, j]),
                            (r2_rows[i, j], r2_cols[i, j], r2_wts[i, j])]:

            # Check if the receiver is valid and has a weight
            if (w > 0 and 0 <= ri < nrows and 0 <= rj < ncols and 
                not mask[ri, rj] and (ri != i or rj != j)):
                acc[ri, rj] += flow * w
                inflow_count[ri, rj] -= 1

                # Add to queue when all inflows are processed
                if inflow_count[ri, rj] == 0:
                    queue.append((ri, rj))

    return acc
