"""
polygoniser.py
~ Basin Polygon Mapper
This module contains the polygoniser function for the the basin mapping process.
"""
import os
import numpy as np

from collections import defaultdict
from shapely.ops import unary_union
from shapely.geometry import Polygon, mapping
from skimage.measure import find_contours
from concurrent.futures import ProcessPoolExecutor

from utils.constants import DATA_CELL_SIZE


# Global variables for polygoniser worker
_poly_worker_labels = None
_poly_worker_acc_dem = None
_poly_worker_outlets = None
_poly_worker_ncols   = None
_poly_worker_transform = None


def _init_polygoniser_worker(labels, acc_dem, outlet_map, ncols, transform):
    """
    Called once per worker process to inject the large arrays & transform
    into module‐level globals, avoiding per‐task pickling.
    """
    global _poly_worker_labels, _poly_worker_acc_dem, _poly_worker_outlets
    global _poly_worker_ncols, _poly_worker_transform

    # Set globals
    _poly_worker_labels    = labels
    _poly_worker_acc_dem   = acc_dem
    _poly_worker_outlets   = outlet_map
    _poly_worker_ncols     = ncols
    _poly_worker_transform = transform


def _polygonise_single_feature(label_val):
    """
    Process a single basin label into a GeoJSON feature.
    """
    # Build properties
    props = {'basin_id': int(label_val)}
    if label_val in _poly_worker_outlets:
        coords = _poly_worker_outlets[label_val]                                            # type: ignore
        props['outlet_accum'] = float(max(_poly_worker_acc_dem[i, j] for i, j in coords))   # type: ignore
        props['basin_area']   = round(props['outlet_accum'] * (DATA_CELL_SIZE**2) / 1e6, 1) # type: ignore

    # Mask & trace contours
    mask = (_poly_worker_labels == label_val)
    polys = []
    for contour in find_contours(mask.astype(np.uint8), level=0.5):
        coords = [_poly_worker_transform * (pt[1], pt[0]) for pt in contour] # type: ignore

        # Build polygon
        poly = Polygon(coords)
        if poly.is_valid and poly.area > 0:
            polys.append(poly)

    if not polys:
        return None

    # Merge polygons of a single label
    merged = unary_union(polys)
    if not (merged.is_valid and merged.area > 0):
        return None

    # Build GeoJSON feature
    return {
        'type': 'Feature',
        'properties': props,
        'geometry': mapping(merged)
    }


def polygonise_features_parallel(
        labels, transform, crs, acc_dem, outlets, ncols,
        n_workers=os.cpu_count()
    ):
    """
    A parallel implementation of polygonising features,
    using a pool initialiser and a dynamic chunksize.
    """
    # Build an outlet_map
    outlet_map = defaultdict(list)

    # Add each outlet to the outlet_map
    for out_idx in outlets:
        i, j = divmod(out_idx, ncols)
        lab = labels[i, j]
        if lab:
            outlet_map[lab].append((i, j))

    # Gather all non‑zero labels
    unique_labels = [int(lab) for lab in np.unique(labels) if lab != 0]

    # Calculate chunksize dynamically
    chunksize = max(1, len(unique_labels) // n_workers) # type: ignore

    # Launch pool with initialiser
    with ProcessPoolExecutor(
        max_workers=n_workers,
        initializer=_init_polygoniser_worker,
        initargs=(labels, acc_dem, outlet_map, ncols, transform)
    ) as exe:
        results = exe.map(_polygonise_single_feature, unique_labels, chunksize=chunksize)
        features = [feat for feat in results if feat]

    # Build final GeoJSON
    geojson = {
        'type': 'FeatureCollection',
        'crs': {
            'type': 'name',
            'properties': {'name': crs.to_string()}
        },
        'features': features
    }

    return geojson
