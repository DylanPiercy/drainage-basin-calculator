#!/usr/bin/env python3

import sys
import json
import rasterio
import numpy as np

from pathlib import Path
from rasterio.features import shapes

# from utils import neighbour_offsets

# TODO: make all ocean cells nodata, not 0, and make ocean cells that have land neighbor cells 0.

# TODO: Move to geo_utils.py
nbr_offsets = np.array([
    (-1,  0),  # N
    (-1, +1),  # NE
    ( 0, +1),  # E
    (+1, +1),  # SE
    (+1,  0),  # S
    (+1, -1),  # SW
    ( 0, -1),  # W
    (-1, -1)   # NW
], dtype=np.int32)


def reconstruct_receivers(angle, nodata):
    """
    From a continuous flow-angle array, reconstruct the two discrete
    receivers (lower/upper) and split-weights for D-infinity.
    """
    nrows, ncols = angle.shape
    lower_i = np.full((nrows, ncols), -1, dtype=np.int32)
    lower_j = np.full((nrows, ncols), -1, dtype=np.int32)
    upper_i = np.full((nrows, ncols), -1, dtype=np.int32)
    upper_j = np.full((nrows, ncols), -1, dtype=np.int32)
    w_low   = np.zeros((nrows, ncols), dtype=np.float64)
    w_up    = np.zeros((nrows, ncols), dtype=np.float64)

    for i in range(nrows):
        for j in range(ncols):
            a = angle[i, j]
            if a == nodata or np.isnan(a):
                continue
            k = int(a // 45) % 8
            k2 = (k + 1) % 8
            delta = (a % 45.0) / 45.0
            w_low[i, j] = 1.0 - delta
            w_up[i, j]  = delta
            di_low, dj_low = nbr_offsets[k]
            di_up,   dj_up = nbr_offsets[k2]
            lower_i[i, j] = i + di_low
            lower_j[i, j] = j + dj_low
            upper_i[i, j] = i + di_up
            upper_j[i, j] = j + dj_up

    return lower_i, lower_j, upper_i, upper_j, w_low, w_up


def delineate_basins(angle_tif, acc_tif, threshold, out_geojson):
    """
    Delineate basins using precomputed flow-angle and flow-accumulation TIFFs.
    """
    # Load flow-angle
    with rasterio.open(angle_tif) as src:
        angle = src.read(1)
        nodata = src.nodata
        transform = src.transform
        crs = src.crs

    # Load accumulation
    with rasterio.open(acc_tif) as src:
        acc = src.read(1)

    # Mask ocean or no-data
    mask = (acc <= 0) | np.isnan(acc)

    # Reconstruct receivers & weights
    lower_i, lower_j, upper_i, upper_j, w_low, w_up = reconstruct_receivers(angle, nodata)

    nrows, ncols = angle.shape
    size = nrows * ncols

    # Identify outlets
    outlets = []
    for i in range(nrows):
        for j in range(ncols):
            if mask[i, j] or acc[i, j] <= threshold:
                continue
            # check downstream terminus
            coords = [(lower_i[i,j], lower_j[i,j]), (upper_i[i,j], upper_j[i,j])]
            if all(
                (ri < 0 or ri >= nrows or rj < 0 or rj >= ncols
                or mask[ri, rj] or acc[ri, rj] <= threshold)
                for ri, rj in coords
            ):
                outlets.append(i * ncols + j)

    # Build reverse adjacency
    upstream = [[] for _ in range(size)]
    for i in range(nrows):
        for j in range(ncols):
            idx = i * ncols + j
            if mask[i, j]:
                continue
            for ri, rj in [(lower_i[i,j], lower_j[i,j]), (upper_i[i,j], upper_j[i,j])]:
                if 0 <= ri < nrows and 0 <= rj < ncols and not mask[ri, rj]:
                    upstream[ri*ncols + rj].append(idx)

    # Flood-fill upstream
    labels = np.zeros(size, dtype=np.int32)
    label_id = 1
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
    labels = labels.reshape((nrows, ncols))

    # Polygonize features
    features = []
    for geom, val in shapes(labels.astype('int32'), mask=(labels>0), transform=transform):
        features.append({
            'type':'Feature',
            'properties':{'basin_id':int(val)},
            'geometry':geom
        })
    geojson = {'type':'FeatureCollection', 'crs':{'type':'name','properties':{'name':crs.to_string()}}, 'features':features}

    # Ensure output directory exists
    out_dir = Path(out_geojson).parent
    out_dir.mkdir(parents=True, exist_ok=True)

    # Write output
    with open(out_geojson, 'w') as f:
        json.dump(geojson, f)
    print(f"Wrote {len(features)} basin polygons to {out_geojson}")

if __name__ == '__main__':
    if len(sys.argv) != 5:
        print('Usage: python basin_delineation.py <flow_angle.tif> <flow_acc.tif> <threshold> <output.geojson>')
        sys.exit(1)
    _, angle_path, acc_path, thresh_str, out_geojson = sys.argv
    delineate_basins(angle_path, acc_path, float(thresh_str), out_geojson)
