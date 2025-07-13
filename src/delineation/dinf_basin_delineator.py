#!/usr/bin/env python3

import sys
import json
import rasterio
import math
import numpy as np

from pathlib import Path
from rasterio.features import shapes
from utils import nbr_offsets, THRESHOLD
from utils.paths import BASINS_DIR, DINF_BASIN_SUF


def _load_geotiffs(dir_tif, acc_tif):
    """
    Load flow direction and accumulation GeoTIFFs.
    Returns the direction array, accumulation array, nodata value, transform, and CRS.
    """
    with rasterio.open(dir_tif) as src:
        dir_dem = src.read(1)
        nodata = src.nodata
        transform = src.transform
        crs = src.crs

    with rasterio.open(acc_tif) as src:
        acc_dem = src.read(1)

    return dir_dem, acc_dem, nodata, transform, crs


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


def _reconstruct_dinf_receivers(dir_dem):
    """
    From a D-infinity angle raster, determine the two downstream neighbors for each cell.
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

def _identify_dinf_outlets(dir_dem, acc_dem, mask, r1_rows, r1_cols, r2_rows, r2_cols):
    """'
    Identify D-infinity outlets.
    """
    nrows, ncols = dir_dem.shape
    outlets = []

    for i in range(nrows):
        for j in range(ncols):
            if mask[i, j] or acc_dem[i, j] < THRESHOLD:
                continue

            if math.isnan(dir_dem[i, j]):
                outlets.append(i * ncols + j)
                continue

            # Check primary receiver
            r1_out = (r1_rows[i,j] < 0 or r1_rows[i,j] >= nrows or
                      r1_cols[i,j] < 0 or r1_cols[i,j] >= ncols or
                      mask[r1_rows[i,j], r1_cols[i,j]])
            # Check secondary receiver
            r2_out = (r2_rows[i,j] < 0 or r2_rows[i,j] >= nrows or
                      r2_cols[i,j] < 0 or r2_cols[i,j] >= ncols or
                      mask[r2_rows[i,j], r2_cols[i,j]])

            # An outlet if both receivers are outside or masked
            if r1_out and r2_out:
                outlets.append(i * ncols + j)
                
    return outlets

def _build_dinf_reverse_adjacency(nrows, ncols, r1_rows, r1_cols, r2_rows, r2_cols, mask):
    """
    Build reverse adjacency for D-infinity, linking to two downstream cells.
    """
    size = nrows * ncols
    upstream = [[] for _ in range(size)]

    for i in range(nrows):
        for j in range(ncols):
            if mask[i, j]:
                continue
            
            idx = i * ncols + j
            # Add to first receiver's upstream list
            ri1, rj1 = r1_rows[i, j], r1_cols[i, j]
            if 0 <= ri1 < nrows and 0 <= rj1 < ncols and not mask[ri1, rj1]:
                upstream[ri1 * ncols + rj1].append(idx)
            
            # Add to second receiver's upstream list if it's different
            ri2, rj2 = r2_rows[i, j], r2_cols[i, j]
            if (ri1, rj1) != (ri2, rj2) and (0 <= ri2 < nrows and 0 <= rj2 < ncols and not mask[ri2, rj2]):
                upstream[ri2 * ncols + rj2].append(idx)
                
    return upstream


def delineate_dinf_basin(dir_tif, acc_tif, dem_name):
    """
    Delineate basins using D-infinity flow-direction and flow-accumulation.
    """
    print("\nDelineating D-infinity basins...")
    print(f"Delineating from:\n   - {dir_tif}\n   - {acc_tif}")

    dir_dem, acc_dem, nodata, transform, crs = _load_geotiffs(dir_tif, acc_tif)
    print("Accumulation range:", np.nanmin(acc_dem), "–", np.nanmax(acc_dem))
    mask = (acc_dem <= 0) | np.isnan(acc_dem)
    
    r1_rows, r1_cols, r2_rows, r2_cols = _reconstruct_dinf_receivers(dir_dem)
    outlets = _identify_dinf_outlets(dir_dem, acc_dem, mask, r1_rows, r1_cols, r2_rows, r2_cols)

    if not outlets:
        print("No outlets found. Exiting...")
        return
    print(f"Found {len(outlets)} outlets.")

    nrows, ncols = dir_dem.shape
    upstream = _build_dinf_reverse_adjacency(nrows, ncols, r1_rows, r1_cols, r2_rows, r2_cols, mask)
    labels = _flood_fill_upstream(nrows, ncols, upstream, outlets)
    features_count, geojson = _polygonise_features(labels, transform, crs)

    BASINS_DIR.mkdir(parents=True, exist_ok=True)
    basin_geojson = BASINS_DIR / f"{dem_name}{DINF_BASIN_SUF}"

    with open(basin_geojson, 'w') as f:
        json.dump(geojson, f)

    print(f"Mapped {features_count} basin polygons.")
    print(f"Wrote: {basin_geojson}")
    return basin_geojson


if __name__ == '__main__':
    if len(sys.argv) != 4:
        print('Usage: python dinf_basin_delineation.py <flow_dir.tif> <flow_acc.tif> <dem_name>')
        sys.exit(1)
    
    dir_path = Path(sys.argv[1])
    acc_path = Path(sys.argv[2])
    dem_name_str = sys.argv[3]

    delineate_dinf_basin(dir_path, acc_path, dem_name_str)
