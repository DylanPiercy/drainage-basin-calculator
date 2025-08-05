"""
polygoniser.py
~ Basin Polygon Mapper
This module contains the polygoniser function for the the basin mapping process.
This is required for both D8 and D-Infinity delineation methods.
Runs in parallel using a process pool to speed up the polygonisation of large basins.
"""
import os
import numpy as np
import tempfile

from collections import defaultdict
from shapely.ops import unary_union
from shapely.geometry import Polygon, mapping
from skimage.measure import find_contours
from concurrent.futures import ProcessPoolExecutor

from utils.constants import DATA_CELL_SIZE


# Worker side globals
_poly_worker_labels = None
_poly_worker_acc_dem = None
_poly_worker_outlets = None
_poly_worker_ncols   = None
_poly_worker_transform = None


def _init_polygoniser_worker(
    labels_memmap_path: str,
    acc_memmap_path: str,
    outlet_map: dict[int, list[tuple[int,int]]],
    ncols: int,
    transform
):
    """
    Called once per worker process to inject the large arrays & transform
    into module‐level globals, avoiding per‐task pickling.
    """
    global _poly_worker_labels, _poly_worker_acc_dem, _poly_worker_outlets
    global _poly_worker_ncols, _poly_worker_transform

    # Set globals
    _poly_worker_labels    = np.load(labels_memmap_path, mmap_mode='r')
    _poly_worker_acc_dem   = np.load(acc_memmap_path, mmap_mode='r')
    _poly_worker_outlets   = outlet_map
    _poly_worker_ncols     = ncols
    _poly_worker_transform = transform


def _polygonise_single_feature(label_val: int):
    """
    Process a single basin label into a GeoJSON feature.
    """
    # Build properties
    props = {'basin_id': int(label_val)}
    if _poly_worker_outlets is not None and label_val in _poly_worker_outlets:
        coords_list = _poly_worker_outlets[label_val]

        if len(coords_list) == 1 and len(coords_list[0]) == 3:
            # D-Infinity: use provided max/sum accumulation
            i, j, sum_acc = coords_list[0]                                                          # type: ignore
            props['outlet_accum'] = float(sum_acc)                                                  # type: ignore
        else:
            # D8: pick accumulation from outlet cells
            props['outlet_accum'] = float(max(_poly_worker_acc_dem[i, j] for i, j in coords_list))  # type: ignore

        # Calculate basin area in square kilometres
        props['basin_area']   = round(props['outlet_accum'] * (DATA_CELL_SIZE**2) / 1e6, 1)         # type: ignore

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
        labels, transform, crs, accs, outlets, ncols, outlet_max_accs=None,
        n_workers=os.cpu_count()
    ):
    """
    A parallel implementation of polygonising features,
    using a pool initialiser and a dynamic chunksize.
    """
    print(f"[Delineator]: Polygonising features with {n_workers} workers")

    # Dump arrays to .npy memmap files
    tmpdir     = tempfile.mkdtemp(prefix="basin_memmap_")
    labels_fp  = os.path.join(tmpdir, "labels.npy")
    acc_fp     = os.path.join(tmpdir, "acc.npy")
    np.save(labels_fp, labels)
    np.save(acc_fp,    accs)

    # Build outlet map
    if outlet_max_accs is not None:
        # Each outlet gets its pre-computed max/sum accumulation
        outlet_map = dict()
        for idx, out_idx in enumerate(outlets):
            i, j = divmod(out_idx, ncols)
            lab = labels[i, j]
            if lab:
                # Each entry is a tuple: (i, j, provided_acc)
                outlet_map[lab] = [(i, j, float(outlet_max_accs[idx]))]
    else:
        # Find all outlet cells for each label
        outlet_map = defaultdict(list)
        for out_idx in outlets:
            i, j = divmod(out_idx, ncols)
            lab = labels[i, j]
            if lab:
                outlet_map[lab].append((i, j))

    # Gather all non‑zero labels
    unique_labels = [int(lab) for lab in np.unique(labels) if lab != 0]

    # Calculate chunksize dynamically
    chunksize = max(1, len(unique_labels) // (n_workers * 4)) # type: ignore

    # Launch the process pool
    with ProcessPoolExecutor(
        max_workers=n_workers,
        initializer=_init_polygoniser_worker,
        initargs=(labels_fp, acc_fp, outlet_map, ncols, transform)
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
