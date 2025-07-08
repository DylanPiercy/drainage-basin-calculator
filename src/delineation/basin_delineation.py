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



def _load_geotiffs(dir_tif, acc_tif):
    """
    Load flow direction and accumulation GeoTIFFs.
    Returns the direction array, accumulation array, nodata value, transform, and CRS.
    """
    # Load flow direction GeoTIFF
    with rasterio.open(dir_tif) as src:
        dir_dem = src.read(1)
        nodata = src.nodata
        transform = src.transform
        crs = src.crs

    # Load flow accumulation GeoTIFF
    with rasterio.open(acc_tif) as src:
        acc_dem = src.read(1)

    return dir_dem, acc_dem, nodata, transform, crs


def _reconstruct_receivers(dir_dem, nodata):
    """
    From a continuous flow-angle array, reconstruct the two discrete
    receivers (lower/upper) and split-weights for D-infinity.
    """
    nrows, ncols = dir_dem.shape

    r1_rows = np.full((nrows, ncols), -1, dtype=np.int32)
    r1_cols = np.full((nrows, ncols), -1, dtype=np.int32)
    r1_wts  = np.zeros((nrows, ncols), dtype=np.float64)
    
    r2_rows = np.full((nrows, ncols), -1, dtype=np.int32)
    r2_cols = np.full((nrows, ncols), -1, dtype=np.int32)
    r2_wts  = np.zeros((nrows, ncols), dtype=np.float64)

    for i in range(nrows):
        for j in range(ncols):
            a = dir_dem[i, j]
            if a == nodata or np.isnan(a):
                continue
            k = int(a // 45) % 8
            k2 = (k + 1) % 8
            delta = (a % 45.0) / 45.0
            r1_wts[i, j] = 1.0 - delta
            r2_wts[i, j]  = delta
            di_low, dj_low = nbr_offsets[k]
            di_up,   dj_up = nbr_offsets[k2]
            r1_rows[i, j] = i + di_low
            r1_cols[i, j] = j + dj_low
            r2_rows[i, j] = i + di_up
            r2_cols[i, j] = j + dj_up

    return (r1_rows, r1_cols, r1_wts), (r2_rows, r2_cols, r2_wts)


def _identify_outlets(acc_dem, threshold, mask):
    """
    Identify outlet cells based on flow accumulation and a threshold.
    Returns a list of outlet indices.
    """
    nrows, ncols = acc_dem.shape
    outlets = []
    
    for i in range(nrows):
        for j in range(ncols):
            if mask[i, j] or acc_dem[i, j] <= threshold:
                continue

            # Check if downstream terminus is out of bounds or masked
            coords = [(i + di, j + dj) for di, dj in nbr_offsets]
            if all(
                (ri < 0 or ri >= nrows or rj < 0 or rj >= ncols or mask[ri, rj] or acc_dem[ri, rj] <= threshold)
                for ri, rj in coords
            ):
                outlets.append(i * ncols + j)

    return outlets


def _build_reverse_adjacency(nrows, ncols, r1s, r2s, mask):
    """
    Build reverse adjacency list for upstream cells.
    """
    r1_rows, r1_cols, _ = r1s
    r2_rows, r2_cols, _ = r2s

    size = nrows * ncols
    upstream = [[] for _ in range(size)]

    for i in range(nrows):
        for j in range(ncols):
            idx = i * ncols + j
            if mask[i, j]:
                continue
            for ri, rj in [(r1_rows[i,j], r1_cols[i,j]), (r2_rows[i,j], r2_cols[i,j])]:
                if 0 <= ri < nrows and 0 <= rj < ncols and not mask[ri, rj]:
                    upstream[ri*ncols + rj].append(idx)

    return upstream


def _flood_fill_upstream(nrows, ncols, upstream, outlets):
    """
    Flood-fill upstream from outlet cells.
    Returns a label array where each basin has a unique label.
    """
    size = nrows * ncols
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

    return labels.reshape((nrows, ncols))


def _polygonise_features(labels, transform, crs):
    """
    Polygonise the labeled array into GeoJSON features.
    """
    features = []
    for geom, val in shapes(labels.astype('int32'), mask=(labels > 0), transform=transform):
        features.append({
            'type': 'Feature',
            'properties': {'basin_id': int(val)},
            'geometry': geom
        })
    geojson = {
        'type': 'FeatureCollection',
        'crs': {'type': 'name', 'properties': {'name': crs.to_string()}},
        'features': features
    }

    return len(features), geojson


def delineate_basin(dir_tif, acc_tif, threshold, out_geojson):
    """
    Delineate a basin using precomputed flow-direction and flow-accumulation TIFFs.
    """
    print(f"\nDelineating basin from {dir_tif} and {acc_tif} with threshold {threshold}...")

    # Load direction and accumulation arrays
    dir_dem, acc_dem, nodata, transform, crs = _load_geotiffs(dir_tif, acc_tif)

    # TODO: Check if this over-filters the data
    # Mask ocean or no-data
    mask = (acc_dem <= 0) | np.isnan(acc_dem)

    # Reconstruct receivers & weights
    r1s, r2s = _reconstruct_receivers(dir_dem, nodata)

    # Identify outlets
    outlets = _identify_outlets(acc_dem, threshold, mask)

    # Dimensions of the direction array
    nrows, ncols = dir_dem.shape

    # Build reverse adjacency
    upstream = _build_reverse_adjacency(nrows, ncols, r1s, r2s, mask)

    # Flood-fill upstream
    labels = _flood_fill_upstream(nrows, ncols, upstream, outlets)

    # Polygonize features
    features_count, geojson = _polygonise_features(labels, transform, crs)

    # Ensure output directory exists
    out_dir = Path(out_geojson).parent
    out_dir.mkdir(parents=True, exist_ok=True)

    # Write output
    with open(out_geojson, 'w') as f:
        json.dump(geojson, f)

    # Print summary
    print(f"Wrote {features_count} basin polygons to {out_geojson}")


if __name__ == '__main__':
    """
    Main entry point for the basin delineation script.
    """
    if len(sys.argv) != 5:
        print('Usage: python basin_delineation.py <flow_angle.tif> <flow_acc.tif> <threshold> <output.geojson>')
        sys.exit(1)
    _, angle_path, acc_path, thresh_str, out_geojson = sys.argv

    delineate_basin(angle_path, acc_path, float(thresh_str), out_geojson)
