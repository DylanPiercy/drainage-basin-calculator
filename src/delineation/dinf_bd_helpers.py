"""
dinf_bd_helpers.py
~ D-Infinity Basin Delineator Helpers
This module contains helper functions for the D-Infinity Basin Delineator.
"""
import math
import numpy as np

from utils.constants import nbr_offsets, OUTLET_THRESHOLD


def reconstruct_receivers_dinf(dir_dem: np.ndarray) -> tuple:
    """
    Reconstruct the primary and secondary receivers for the D-Infinity algorithm.
    """
    nrows, ncols = dir_dem.shape
    r1_rows, r1_cols = np.full_like(dir_dem, -1, dtype=int), np.full_like(dir_dem, -1, dtype=int)
    r2_rows, r2_cols = np.full_like(dir_dem, -1, dtype=int), np.full_like(dir_dem, -1, dtype=int)

    for i in range(nrows):
        for j in range(ncols):
            angle = dir_dem[i, j]
            if math.isnan(angle):
                r1_rows[i, j], r1_cols[i, j] = i, j
                r2_rows[i, j], r2_cols[i, j] = i, j
                continue
            facet1 = int(angle / 45.0) % 8
            facet2 = (facet1 + 1) % 8
            di1, dj1 = nbr_offsets[facet1]
            di2, dj2 = nbr_offsets[facet2]
            r1_rows[i, j], r1_cols[i, j] = i + di1, j + dj1
            r2_rows[i, j], r2_cols[i, j] = i + di2, j + dj2

    return r1_rows, r1_cols, r2_rows, r2_cols


def identify_outlets_dinf(dir_dem: np.ndarray, acc_dem: np.ndarray, mask: np.ndarray,
                        r1_rows: np.ndarray, r1_cols: np.ndarray, r2_rows: np.ndarray,
                        r2_cols: np.ndarray) -> list:
    """
    Identify outlet cells as those whose flow receivers (both) lies outside the grid or on masked ground,
    or are pits/flats with sufficient accumulation. Outlets must be above the OUTLET_THRESHOLD.
    """
    nrows, ncols = dir_dem.shape
    outlets = []

    print(f"[Delineator]: Finding outlets with an outlet threshold of {OUTLET_THRESHOLD} or greater")

    for i in range(nrows):
        for j in range(ncols):
            if mask[i, j] or acc_dem[i, j] < OUTLET_THRESHOLD:
                continue

            angle = dir_dem[i, j]

            # If the cell is a pit or flat, it's an outlet
            if math.isnan(angle):
                outlets.append(i * ncols + j)
                continue

            # Get both receivers
            r1i, r1j = r1_rows[i, j], r1_cols[i, j]
            r2i, r2j = r2_rows[i, j], r2_cols[i, j]

            # Check if r1 is out of bounds or masked
            r1_masked = (
                r1i < 0 or r1i >= nrows or
                r1j < 0 or r1j >= ncols or
                mask[r1i, r1j]
            )
            # Check if r2 is out of bounds or masked
            r2_masked = (
                r2i < 0 or r2i >= nrows or
                r2j < 0 or r2j >= ncols or
                mask[r2i, r2j]
            )

            # Both receivers are masked, therefore an outlet
            if r1_masked and r2_masked:
                outlets.append(i * ncols + j)

    return outlets



def build_reverse_adjacency_dinf(nrows: int, ncols: int, r1_rows: np.ndarray, r1_cols: np.ndarray,
                                  r2_rows: np.ndarray, r2_cols: np.ndarray, mask: np.ndarray) -> list:
    """
    Build reverse adjacency list for upstream cells.
    This is a list of lists, where each list contains the indices of all cells that flow into the cell at the index.
    """
    size = nrows * ncols
    upstream = [[] for _ in range(size)]

    for i in range(nrows):
        for j in range(ncols):
            if mask[i, j]:
                continue
            idx = i * ncols + j

            ri1, rj1 = r1_rows[i, j], r1_cols[i, j]
            if 0 <= ri1 < nrows and 0 <= rj1 < ncols and not mask[ri1, rj1]:
                upstream[ri1 * ncols + rj1].append(idx)

            ri2, rj2 = r2_rows[i, j], r2_cols[i, j]
            if (ri1, rj1) != (ri2, rj2) and 0 <= ri2 < nrows and 0 <= rj2 < ncols and not mask[ri2, rj2]:
                upstream[ri2 * ncols + rj2].append(idx)

    return upstream
