"""
flow_acc_d8.py
~ D8 Flow Accumulation
This module contains the D8 flow accumulation algorithm.
"""

from collections import deque

import numpy as np


def calc_flow_accumulation_d8(
    dem: np.ndarray, mask: np.ndarray, nodata: float, r_rows: np.ndarray, r_cols: np.ndarray
) -> np.ndarray:
    """
    Compute D8 flow accumulation by topological order.
    Each cell starts with 1 unit of flow, then adds its flow entirely to its single receiver.
    """
    # Dimensions of the DEM
    nrows, ncols = dem.shape

    # Initialise accumulations to nodata everywhere
    acc = np.full((nrows, ncols), nodata, dtype=np.float64)

    # Set valid (non-nodata) cells to 1.0
    acc[~mask] = 1.0

    # Count inflows for each cell (the number of cells that flow into each cell)
    inflow_count = np.zeros((nrows, ncols), dtype=np.int32)

    for i in range(nrows):
        for j in range(ncols):
            ri, rj = r_rows[i, j], r_cols[i, j]

            if (
                0 <= ri < nrows
                and 0 <= rj < ncols
                and not mask[i, j]
                and not mask[ri, rj]  # skip nodata cells
                and (ri != i or rj != j)
            ):  # skip self-receiving (pits)
                inflow_count[ri, rj] += 1

    # Initialise queue with cells that have no inflow (sources)
    queue = deque((i, j) for i in range(nrows) for j in range(ncols) if inflow_count[i, j] == 0 and not mask[i, j])

    # Propagate flow downstream in topological order
    while queue:
        i, j = queue.popleft()
        ri, rj = r_rows[i, j], r_cols[i, j]

        if (
            0 <= ri < nrows
            and 0 <= rj < ncols
            and not mask[ri, rj]  # skip nodata cells
            and (ri != i or rj != j)
        ):  # skip self-receiving (pits)
            acc[ri, rj] += acc[i, j]
            inflow_count[ri, rj] -= 1

            if inflow_count[ri, rj] == 0:
                queue.append((ri, rj))

    return acc
