"""
bd_helpers.py
~ Basin Delineator Helpers
This module contains helper functions for the Basin Delineator application.
"""
import rasterio
import math
import numpy as np

from pathlib import Path
from skimage.measure import find_contours
from shapely.geometry import Polygon, mapping
from shapely.ops import unary_union
from collections import defaultdict
from rasterio.transform import Affine
from rasterio.crs import CRS

from utils.constants import nbr_offsets, OUTLET_THRESHOLD, DATA_CELL_SIZE


def load_geotiffs(dir_tif: Path, acc_tif: Path) -> \
    tuple[np.ndarray, np.ndarray, float, Affine, CRS, np.ndarray]:
    """
    Load flow direction and accumulation GeoTIFFs.
    """
    # Load flow direction GeoTIFF
    with rasterio.open(dir_tif) as src:
        dir_ma = src.read(1, masked=True)
        dir_dem = dir_ma.data
        mask = dir_ma.mask
        nodata = src.nodata
        transform = src.transform
        crs = src.crs

    # Load flow accumulation GeoTIFF
    with rasterio.open(acc_tif) as src:
        acc_dem = src.read(1)

    if dir_dem is None:
        raise ValueError("Flow direction raster is None")
    if acc_dem is None:
        raise ValueError("Flow accumulation raster is None")

    return dir_dem, acc_dem, nodata, transform, crs, mask


def reconstruct_receivers(dir_dem: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """
    From a D8 flow-direction angle raster, pick each cell’s single downstream neighbour by
    flooring the angle to the nearest 45° sector.
    """
    nrows, ncols = dir_dem.shape

    r_rows = np.zeros((nrows ,ncols), dtype=int)
    r_cols = np.zeros((nrows, ncols), dtype=int)

    # Loop over every cell except the border cells
    for i in range(nrows):
        for j in range(ncols):

            angle = dir_dem[i, j]

            if math.isnan(angle):
                # If angle is NaN, set to self-receive
                r_rows[i, j] = i
                r_cols[i, j] = j
            else:
                # Convert angle to neighbour offset
                facet = int(angle // 45) % 8

                # Get offset
                di, dj = nbr_offsets[facet]

                ri, rj = i + di, j + dj

                # If receiver goes out of bounds, mark cell as self-receiving
                if 0 <= ri < nrows and 0 <= rj < ncols:
                    r_rows[i, j] = ri
                    r_cols[i, j] = rj
                else:
                    # Self-receivers stay at current location
                    r_rows[i, j] = i
                    r_cols[i, j] = j

    return r_rows, r_cols


def identify_outlets(dir_dem: np.ndarray, acc_dem: np.ndarray, mask: np.ndarray) -> list[int]:
    """
    Identify outlet cells as those whose flow receiver lies outside the grid or on masked ground,
    or are pits/flats with sufficient accumulation. Outlets must be above the OUTLET_THRESHOLD.
    """
    nrows, ncols = dir_dem.shape
    outlets = []

    print(f"[Delineator]: Finding outlets with an outlet threshold of {OUTLET_THRESHOLD} or greater")

    for i in range(nrows):
        for j in range(ncols):
            # Skip masked cells
            if mask[i,j]:
                continue
            # Skip cells with low flow accumulation
            if acc_dem[i,j] < OUTLET_THRESHOLD:
                continue

            angle = dir_dem[i, j]

            # If the cell is a pit or flat (NaN angle), it's an outlet.
            if math.isnan(angle):
                outlets.append(i * ncols + j)
                continue

            facet = int(angle // 45) % 8
            di, dj = nbr_offsets[facet]
            ni, nj = i + di, j + dj

            # True outlet if neighbour is off‐grid or masked
            if (
                ni < 0 or ni >= nrows or
                nj < 0 or nj >= ncols or
                mask[ni, nj]
            ):
                outlets.append(i * ncols + j)

    return outlets


def build_reverse_adjacency(nrows: int, ncols: int, r_rows: np.ndarray, r_cols: np.ndarray, mask: np.ndarray) -> list[list[int]]:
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
            ri, rj = r_rows[i, j], r_cols[i, j]

            # If receiver is inside the grid and not masked, link it
            if 0 <= ri < nrows and 0 <= rj < ncols and not mask[ri, rj]:
                upstream[ri * ncols + rj].append(idx)

    return upstream


def flood_fill_upstream(nrows: int, ncols: int, upstream: list[list[int]], outlets: list[int]) -> np.ndarray:
    """
    Flood-fill upstream from outlet cells.
    This is a 1D array, where each element is the label of the basin that the cell belongs to.
    """
    size = nrows * ncols
    labels = np.zeros(size, dtype=np.int32)
    label_id = 1

    # Flood-fill from each outlet
    for out_idx in outlets:
        if labels[out_idx] != 0:
            continue

        stack = [out_idx]

        while stack:
            cur = stack.pop()
            if labels[cur] != 0:
                continue

            labels[cur] = label_id

            for up in upstream[cur]:
                if labels[up] == 0:
                    stack.append(up)

        label_id += 1

    return labels.reshape((nrows, ncols))


def polygonise_features(labels: np.ndarray, transform: Affine, crs: CRS,
                        acc_dem: np.ndarray, outlets: list[int], ncols: int) -> tuple[int, dict]:
    """
    Polygonise the labeled array into GeoJSON features using 8-connectivity,
    merging all polygons that share the same basin label and adding properties to each basin.
    """
    features = []
    label_polygons = defaultdict(list)
    unique_labels = np.unique(labels)

    # Map from label to outlet indices.
    label_to_outlet_accum = {}

    # Build a map from label to all its outlet indices
    if outlets is not None and ncols is not None:
        outlet_label_map = defaultdict(list)

        for out_idx in outlets:
            i, j = divmod(out_idx, ncols)
            label = labels[i, j]
            if label != 0:
                outlet_label_map[label].append((i, j))

        # For each label, get the max accumulation at its outlets
        for label, ij_list in outlet_label_map.items():
            accs = [float(acc_dem[i, j]) for (i, j) in ij_list]
            if accs:
                label_to_outlet_accum[label] = max(accs)

    for label_val in unique_labels:
        if label_val == 0:
            continue  # skip background

        # Create a binary mask for this label
        mask = labels == label_val

        # Use 8-connectivity to trace the outline
        contours = find_contours(mask.astype(np.uint8), level=0.5)

        # Convert from (row, col) to (x, y) using transform
        for contour in contours:
            coords = [transform * (c[1], c[0]) for c in contour]
            poly = Polygon(coords)
            if poly.is_valid and poly.area > 0:
                label_polygons[label_val].append(poly)

    # Merge all polygons for each label
    for label_val, poly_list in label_polygons.items():
        merged_poly = unary_union(poly_list)

        if merged_poly.is_valid and merged_poly.area > 0:
            props = {'basin_id': int(label_val)}

            if label_val in label_to_outlet_accum:
                props['outlet_accum'] = float(label_to_outlet_accum[label_val])  # type: ignore
                props['basin_area'] = round(float(label_to_outlet_accum[label_val] * (DATA_CELL_SIZE ** 2) / 1000000), 1)  # type: ignore

            features.append({
                'type': 'Feature',
                'properties': props,
                'geometry': mapping(merged_poly)
            })

    geojson = {
        'type': 'FeatureCollection',
        'crs': {'type': 'name', 'properties': {'name': crs.to_string()}},
        'features': features
    }
    

    return len(features), geojson
