"""
polygoniser.py
~ Basin Polygon Mapper
This module contains the polygoniser function for the the basin mapping process.
This is required for both D8 and D-Infinity delineation methods.
Runs in parallel using a process pool to speed up the polygonisation of large basins.
"""

import os
import tempfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime

import numpy as np
from pyproj import Geod
from shapely.geometry import Polygon, mapping
from shapely.ops import unary_union
from skimage.measure import find_contours

from config import Config

# Worker side globals
_poly_worker_labels = None
_poly_worker_acc_dem = None
_poly_worker_outlets = None
_poly_worker_ncols = None
_poly_worker_transform = None
_poly_worker_row_areas = None


def _calculate_row_areas(transform, crs, nrows: int) -> np.ndarray:
    """Calculate the WGS84 ellipsoidal area (m²) of a raster cell in each row."""
    if crs is None or crs.to_epsg() != 4326:
        raise ValueError("Basin area calculation requires a WGS84 geographic raster (EPSG:4326).")

    if transform.b != 0 or transform.d != 0 or transform.a <= 0 or transform.e >= 0:
        raise ValueError("Basin area calculation requires a north-up, unrotated raster.")

    geod = Geod(ellps="WGS84")
    row_areas = np.empty(nrows, dtype=np.float64)

    # Cell area depends on latitude and the actual raster pixel dimensions.
    for row in range(nrows):
        north = transform.f + row * transform.e
        south = north + transform.e

        area, _ = geod.polygon_area_perimeter(
            [0, transform.a, transform.a, 0],
            [north, north, south, south],
        )
        row_areas[row] = abs(area)

    return row_areas


def _init_polygoniser_worker(
    labels_memmap_path: str,
    acc_memmap_path: str,
    outlet_map: dict[int, list[tuple[int, int]]],
    ncols: int,
    transform,
    row_areas: np.ndarray,
):
    """
    Called once per worker process to inject the large arrays & transform
    into module-level globals, avoiding per-task pickling.
    """
    global _poly_worker_labels, _poly_worker_acc_dem, _poly_worker_outlets
    global _poly_worker_ncols, _poly_worker_transform, _poly_worker_row_areas

    # Set globals
    _poly_worker_labels = np.load(labels_memmap_path, mmap_mode="r")
    _poly_worker_acc_dem = np.load(acc_memmap_path, mmap_mode="r")
    _poly_worker_outlets = outlet_map
    _poly_worker_ncols = ncols
    _poly_worker_transform = transform
    _poly_worker_row_areas = row_areas


def _polygonise_single_feature(label_val: int):
    """
    Process a single basin label into a GeoJSON feature.
    """
    # Build properties
    props: dict[str, int | float] = {"basin_id": int(label_val)}
    if _poly_worker_outlets is not None and label_val in _poly_worker_outlets:
        coords_list = _poly_worker_outlets[label_val]

        if len(coords_list) == 1 and len(coords_list[0]) == 3:
            # D-Infinity: use provided max/sum accumulation
            i, j, sum_acc = coords_list[0]  # type: ignore
            props["outlet_accum"] = float(sum_acc)  # type: ignore
        else:
            # D8: pick accumulation from outlet cells
            props["outlet_accum"] = float(max(_poly_worker_acc_dem[i, j] for i, j in coords_list))  # type: ignore

    # Calculate the area of cells assigned to this basin in square kilometres.
    mask = _poly_worker_labels == label_val
    if _poly_worker_row_areas is None:
        raise RuntimeError("Polygoniser worker row areas have not been initialised.")

    row_counts = np.count_nonzero(mask, axis=1)
    area_m2 = float(np.dot(row_counts, _poly_worker_row_areas))
    props["basin_area"] = round(area_m2 / 1e6, 1)

    # Trace contours
    polys = []
    for contour in find_contours(mask.astype(np.uint8), level=0.5):
        coords = [_poly_worker_transform * (pt[1], pt[0]) for pt in contour]  # type: ignore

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
    return {"type": "Feature", "properties": props, "geometry": mapping(merged)}


def polygonise_features_parallel(
    labels, transform, crs, accs, outlets, ncols, outlet_max_accs=None, *, config: Config
):
    """
    A parallel implementation of polygonising features,
    using a pool initialiser and a dynamic chunksize.
    """
    n_workers = config.processing.workers
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"[Delineator]: Polygonising features with {n_workers} workers")

    # Pre-compute cell areas once for all basin workers.
    row_areas = _calculate_row_areas(transform, crs, labels.shape[0])

    # Dump arrays to .npy memmap files
    tmpdir = tempfile.mkdtemp(prefix=f"basin_memmap_{timestamp}_", dir=config.paths.temp_dir)
    labels_fp = os.path.join(tmpdir, "labels.npy")
    acc_fp = os.path.join(tmpdir, "acc.npy")
    np.save(labels_fp, labels)
    np.save(acc_fp, accs)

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
    chunksize = max(1, len(unique_labels) // (n_workers * 4))  # type: ignore

    # Launch the process pool
    with ProcessPoolExecutor(
        max_workers=n_workers,
        initializer=_init_polygoniser_worker,
        initargs=(labels_fp, acc_fp, outlet_map, ncols, transform, row_areas),
    ) as exe:
        results = exe.map(_polygonise_single_feature, unique_labels, chunksize=chunksize)
        features = [feat for feat in results if feat]

    # Build final GeoJSON
    geojson = {
        "type": "FeatureCollection",
        "crs": {"type": "name", "properties": {"name": crs.to_string()}},
        "features": features,
    }

    return geojson
