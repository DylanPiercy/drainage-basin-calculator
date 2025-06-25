# basin_delineation.py
# Delineate drainage basins from a filled DEM using D-infinity outputs

import sys
import json
import numpy as np
import rasterio
from rasterio.features import shapes
from d_infinity.flow_direction import d_infinity_flow_direction
from d_infinity.flow_accumulation import flow_accumulation


def delineate_basins(dem, nodata, li, lj, ui, uj, acc, threshold):
    """
    Label each cell by which outlet (flow_accumulation > threshold) it drains to.
    Returns a 2D integer array `labels` with values 0 (no basin) or 1..N (basin IDs).
    """
    nrows, ncols = dem.shape
    size = nrows * ncols

    # Build reverse-flow adjacency: for each cell index, list of upstream indices
    upstream = [[] for _ in range(size)]
    for i in range(nrows):
        for j in range(ncols):
            if dem[i, j] == nodata:
                continue
            idx = i * ncols + j
            # two downstream receivers
            for ri, rj in ((li[i,j], lj[i,j]), (ui[i,j], uj[i,j])):
                if 0 <= ri < nrows and 0 <= rj < ncols:
                    ridx = ri * ncols + rj
                    upstream[ridx].append(idx)

    # Identify outlets
    outlets = [i * ncols + j for i, j in zip(*np.where(acc > threshold))]

    labels = np.zeros(size, dtype=np.int32)
    label_id = 1
    for out_idx in outlets:
        if labels[out_idx] != 0:
            continue
        # flood upstream from this outlet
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


def main(dem_path, threshold_str, out_geojson):
    threshold = float(threshold_str)
    # Load DEM
    with rasterio.open(dem_path) as src:
        dem = src.read(1)
        nodata = src.nodata
        transform = src.transform
        crs = src.crs

    # Compute flow direction & weights
    angle, li, lj, ui, uj, w_low, w_up = \
        d_infinity_flow_direction(dem, transform.a, -transform.e, nodata)

    # Compute flow accumulation
    acc = flow_accumulation(dem, nodata, li, lj, ui, uj, w_low, w_up)

    # Delineate basins
    labels = delineate_basins(dem, nodata, li, lj, ui, uj, acc, threshold)

    # Polygonize
    mask = labels > 0
    features = []
    for geom, val in shapes(labels.astype('int32'), mask=mask, transform=transform):
        features.append({
            'type': 'Feature',
            'properties': {'basin_id': int(val)},
            'geometry': geom
        })

    # Write GeoJSON
    geojson = {
        'type': 'FeatureCollection',
        'crs': {'type': 'name', 'properties': {'name': crs.to_string()}},
        'features': features
    }
    with open(out_geojson, 'w') as f:
        json.dump(geojson, f)

    print(f"Wrote {len(features)} basin polygons to {out_geojson}")


if __name__ == '__main__':
    if len(sys.argv) != 4:
        print('Usage: python basin_delineation.py <filled_dem.tif> <threshold> <output.geojson>')
        sys.exit(1)
    main(*sys.argv[1:])
