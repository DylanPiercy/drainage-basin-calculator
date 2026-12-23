"""
dinf_bd_helpers.py
~ D-Infinity Basin Delineator Helpers
This module contains helper functions for dinf_basin_delineator.py
"""

import numpy as np
from scipy.ndimage import binary_dilation, label

from config import Config


def identify_outlets_dinf(
    r1_rows: np.ndarray,
    r1_cols: np.ndarray,
    r2_rows: np.ndarray,
    r2_cols: np.ndarray,
    accumulations: np.ndarray,
    mask: np.ndarray,
    *,
    config: Config,
) -> list[int]:
    """
    Identify outlet cells as those whose flow receiver lies outside the grid, on masked ground,
    or are terminated in pits with sufficient accumulation.
    """
    nrows, ncols = accumulations.shape
    outlets = []

    for i in range(nrows):
        for j in range(ncols):
            if mask[i, j] or accumulations[i, j] < (
                config.hydrology.outlet_threshold_cells / config.hydrology.dinf_outlet_divisor
            ):
                continue

            # Both receivers self-receiving
            if (r1_rows[i, j] == i and r1_cols[i, j] == j) and (r2_rows[i, j] == i and r2_cols[i, j] == j):
                outlets.append(i * ncols + j)
                continue

            # Outlet if either receiver points to nodata/masked/out of bounds
            r1i, r1j = r1_rows[i, j], r1_cols[i, j]
            r2i, r2j = r2_rows[i, j], r2_cols[i, j]
            r1_invalid = r1i < 0 or r1i >= nrows or r1j < 0 or r1j >= ncols or mask[r1i, r1j]
            r2_invalid = r2i < 0 or r2i >= nrows or r2j < 0 or r2j >= ncols or mask[r2i, r2j]

            if r1_invalid or r2_invalid:
                outlets.append(i * ncols + j)

    return outlets


def cluster_outlets(outlets: list[int], nrows: int, ncols: int, *, config: Config) -> list[list[int]]:
    """
    Group adjacent outlet cells into clusters, clustered by a specified radius.
    Returns a list of lists, where each sublist contains the flat indices of a cluster.
    """
    dilation_radius = config.hydrology.cluster_radius_cells

    outlet_mask = np.zeros((nrows, ncols), dtype=bool)
    for out_idx in outlets:
        i, j = divmod(out_idx, ncols)
        outlet_mask[i, j] = True

    # Dilate the outlet mask by the specified radius
    struct_dilate = np.ones((2 * dilation_radius + 1, 2 * dilation_radius + 1), dtype=bool)
    dilated_mask = binary_dilation(outlet_mask, structure=struct_dilate)

    # Only keep clusters that overlap with at least one original outlet cell
    combined_mask = outlet_mask | dilated_mask

    # For labeling use 2D 8-connectivity
    struct_label = np.ones((3, 3), dtype=bool)
    labeled, num_clusters = label(combined_mask, structure=struct_label)  # type: ignore

    # For each cluster find original outlet cells
    clusters = []
    for k in range(1, num_clusters + 1):
        cluster_indices = np.flatnonzero((labeled == k) & outlet_mask)
        if len(cluster_indices) > 0:
            clusters.append(list(cluster_indices))

    return clusters


def pick_representative_outlets(
    clusters: list[list[int]], accumulations: np.ndarray, nodata: float, *, config: Config
) -> tuple[list[tuple[int, float]], int]:
    """
    For each cluster, pick the cell with the highest accumulation as representative,
    and sum the accumulations of all outlets in the cluster to apply to the representative outlet.
    Skips any clusters where the combined accumulation is below the outlet threshold.
    """
    reps = []
    nrows, ncols = accumulations.shape
    endorheic_count = 0

    for cluster in clusters:
        max_acc = -np.inf
        rep = None
        total_acc = 0.0
        all_endorheic = True

        # Iterate through the cluster to find the representative
        for outlet in cluster:
            acc = accumulations.flat[outlet]
            total_acc += acc

            if acc > max_acc:
                max_acc = acc
                rep = outlet

            # Check if all 8 neighbours are valid (not nodata)
            i, j = divmod(outlet, ncols)
            neighbours = accumulations[i - 1 : i + 2, j - 1 : j + 2]
            if not np.all(neighbours != nodata):
                all_endorheic = False
            continue

        if total_acc >= config.hydrology.outlet_threshold_cells and rep is not None:
            reps.append((rep, total_acc))
            if all_endorheic:
                endorheic_count += 1

    return reps, endorheic_count


def build_reverse_adjacency_dinf(
    nrows: int,
    ncols: int,
    r1_rows: np.ndarray,
    r1_cols: np.ndarray,
    r2_rows: np.ndarray,
    r2_cols: np.ndarray,
    mask: np.ndarray,
) -> list[list[int]]:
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
