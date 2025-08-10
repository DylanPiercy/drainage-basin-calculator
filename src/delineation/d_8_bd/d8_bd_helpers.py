"""
d8_bd_helpers.py
~ D8 Basin Delineator Helpers
This module contains helper functions for d8_basin_delineator.py
"""
import numpy as np

from utils.constants import OUTLET_THRESHOLD


def identify_outlets_d8(r_rows: np.ndarray, r_cols: np.ndarray, accumulations: np.ndarray,
                        mask: np.ndarray, nodata: float) -> tuple[list[int], int]:
    """
    Identify outlet cells as those whose flow receiver lies outside the grid, on masked ground,
    or are terminated in pits with sufficient accumulation.
    """
    nrows, ncols = accumulations.shape
    outlets = []
    endorheic_count = 0

    for i in range(1, nrows-1):
        for j in range(1, ncols-1):
            if mask[i, j]:
                continue
            if accumulations[i, j] < OUTLET_THRESHOLD:
                continue

            ri, rj = r_rows[i, j], r_cols[i, j]

            # Outlet if self-receiving
            if ri == i and rj == j:
                outlets.append(i * ncols + j)

                # Check if all 8 neighbours are valid (not nodata)
                neighbours = accumulations[i-1:i+2, j-1:j+2]
                if np.all(neighbours != nodata):
                    endorheic_count += 1
                continue

            # Outlet if receiver is off-grid or masked
            if (
                ri < 0 or ri >= nrows or
                rj < 0 or rj >= ncols or
                mask[ri, rj]
            ):
                outlets.append(i * ncols + j)

    return outlets, endorheic_count


# def build_reverse_adjacency_d8(nrows: int, ncols: int, r_rows: np.ndarray, r_cols: np.ndarray, mask: np.ndarray) -> list[list[int]]:
#     """
#     Build reverse adjacency list for upstream cells.
#     This is a list of lists, where each list contains the indices of all cells that flow into the cell at the index.
#     """
#     size = nrows * ncols
#     upstream = [[] for _ in range(size)]

#     for i in range(nrows):
#         for j in range(ncols):
#             if mask[i, j]:
#                 continue

#             idx = i * ncols + j
#             ri, rj = r_rows[i, j], r_cols[i, j]

#             # If receiver is inside the grid and not masked, link it
#             if 0 <= ri < nrows and 0 <= rj < ncols and not mask[ri, rj]:
#                 upstream[ri * ncols + rj].append(idx)

#     return upstream


def build_reverse_adjacency_d8(nrows: int, ncols: int,
                                r_rows: np.ndarray, r_cols: np.ndarray,
                                mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """
    Temp test
    """
    size = nrows * ncols
    # Flatten indices
    idx = np.arange(size, dtype=np.int32)
    rr  = r_rows.reshape(-1)
    rc  = r_cols.reshape(-1)
    msk = mask.reshape(-1)

    # Valid “edge”: source not masked AND receiver inside grid & not masked
    valid = (~msk) & (rr >= 0) & (rr < nrows) & (rc >= 0) & (rc < ncols)
    recv  = rr[valid] * ncols + rc[valid]
    src   = idx[valid]

    # Remove edges whose receiver is masked
    recv_mask = mask.reshape(-1)[recv]
    src  = src[~recv_mask]
    recv = recv[~recv_mask]

    # CSR build: counts per receiver -> offsets
    counts  = np.bincount(recv, minlength=size)
    offsets = np.zeros(size + 1, dtype=np.int64)
    np.cumsum(counts, out=offsets[1:])

    # Place sources into a contiguous neighbors array
    neighbors = np.empty_like(src)
    # We need running positions; make a copy to mutate
    pos = offsets[:-1].copy()
    for s, r in zip(src, recv):
        neighbors[pos[r]] = s
        pos[r] += 1

    return neighbors, offsets  # CSR: upstream of node u is neighbors[offsets[u]:offsets[u+1]]

