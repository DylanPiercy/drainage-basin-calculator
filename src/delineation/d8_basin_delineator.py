import sys
import json
import rasterio
import math
import numpy as np

from shapely.geometry import Polygon, mapping
from skimage.measure import find_contours
from shapely.ops import unary_union
from collections import defaultdict

from utils.constants import nbr_offsets, OUTLET_THRESHOLD, DATA_CELL_SIZE
from utils.paths import BASINS_DIR, D8_BASIN_SUF


def _load_geotiffs(dir_tif, acc_tif):
    """
    Load flow direction and accumulation GeoTIFFs.
    Returns the direction array, accumulation array, nodata value, transform, and CRS.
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

    return dir_dem, acc_dem, nodata, transform, crs, mask


def _reconstruct_receivers(dir_dem):
    """
    From a D8 flow-direction angle raster (0,45,…315°), pick each cell’s single downstream neighbor by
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
                    # self-receiving: stays at current location
                    r_rows[i, j] = i
                    r_cols[i, j] = j

    return r_rows, r_cols


def _identify_outlets(dir_dem, acc_dem, mask):
    """
    Identify outlet cells as those whose flow receiver lies outside the grid or on masked ground,
    or are pits/flats with sufficient accumulation.
    Returns a flat list of outlet indices (i*ncols + j).
    """
    nrows, ncols = dir_dem.shape
    outlets = []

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

            # True outlet if neighbor is off‐grid or masked
            if (
                ni < 0 or ni >= nrows or
                nj < 0 or nj >= ncols or
                mask[ni, nj]
            ):
                outlets.append(i * ncols + j)

    return outlets


def _build_reverse_adjacency(nrows, ncols, r_rows, r_cols, mask):
    """
    Build reverse adjacency list for upstream cells.
    """
    size = nrows * ncols
    upstream = [[] for _ in range(size)]

    for i in range(nrows):
        for j in range(ncols):
            if mask[i, j]:
                continue

            idx = i * ncols + j
            ri, rj = r_rows[i, j], r_cols[i, j]

            # if receiver is inside the grid and not masked, link it
            if 0 <= ri < nrows and 0 <= rj < ncols and not mask[ri, rj]:
                upstream[ri * ncols + rj].append(idx)

    return upstream


def _flood_fill_upstream(nrows, ncols, upstream, outlets):
    """
    Flood-fill upstream from outlet cells.
    Returns a label array where each basin has a unique label.
    """
    size = nrows * ncols
    labels = np.zeros(size, dtype=np.int32)
    label_id = 1

    used_ids = set()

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
        used_ids.add(label_id)
        label_id += 1

    return labels.reshape((nrows, ncols))


def _polygonise_features(labels, transform, crs, acc_dem=None, outlets=None, ncols=None):
    """
    Polygonise the labeled array into GeoJSON features using 8-connectivity,
    merging all polygons that share the same basin label.
    Optionally, if acc_dem, outlets, and ncols are provided, add outlet accumulation to properties.
    """
    features = []
    label_polygons = defaultdict(list)
    unique_labels = np.unique(labels)

    # Map from label to outlet indices (if info provided)
    label_to_outlet_accum = {}
    if acc_dem is not None and outlets is not None and ncols is not None:
        # Build a map from label to all its outlet indices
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

        for contour in contours:
            # Convert from (row, col) to (x, y) using transform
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


def delineate_d8_basin(dir_tif, acc_tif, dem_name):
    """
    Delineate a basin using precomputed flow-direction and flow-accumulation TIFFs.
    """
    print("\nDelineating D8 basins...")
    print(f"Delineating from:\n   - {dir_tif}\n   - {acc_tif}")

    # Load direction and accumulation arrays
    dir_dem, acc_dem, nodata, transform, crs, mask = _load_geotiffs(dir_tif, acc_tif)

    # Print accumulation range
    print("Accumulation range:", 
        np.nanmin(acc_dem[acc_dem != nodata]), "–", np.nanmax(acc_dem[acc_dem != nodata]))

    # Reconstruct receivers & weights
    r_rows, r_cols = _reconstruct_receivers(dir_dem)

    # Identify outlets
    outlets = _identify_outlets(dir_dem, acc_dem, mask)

    # If no outlets found, exit early
    if not outlets:
        print("No outlets found. Exiting...")
        return
    print(f"Found {len(outlets)} outlets.")

    # Dimensions of the direction array
    nrows, ncols = dir_dem.shape

    # Build reverse adjacency
    upstream = _build_reverse_adjacency(nrows, ncols, r_rows, r_cols, mask)

    # Flood-fill upstream
    labels = _flood_fill_upstream(nrows, ncols, upstream, outlets)

    # Polygonise features (now with outlet accumulation)
    features_count, geojson = _polygonise_features(labels, transform, crs, acc_dem=acc_dem, outlets=outlets, ncols=ncols)

    # Ensure output directory exists
    BASINS_DIR.mkdir(parents=True, exist_ok=True)

    # Define output GeoJSON path
    basin_geojson = BASINS_DIR / f"{dem_name}{D8_BASIN_SUF}"

    # Write output
    with open(basin_geojson, 'w') as f:
        json.dump(geojson, f)

    # Print summary
    print(f"Mapped {features_count} basin polygons.")
    print(f"Wrote: {basin_geojson}")

    return basin_geojson


if __name__ == '__main__':
    """
    Main entry point for the basin delineation script.
    """
    # Check for correct number of command-line arguments
    if len(sys.argv) != 4:
        print('Usage: python basin_delineation.py <flow_dir.tif> <flow_acc.tif> <basins.geojson>')
        sys.exit(1)
    
    # Collect file paths from command-line arguments
    _, angle_path, acc_path, basins_path = sys.argv

    # Delineate the D8 basin
    delineate_d8_basin(angle_path, acc_path, basins_path)
