"""
dinf_basin_delineator.py
~ D-Infinity Basin Delineator
This module contains the main function to delineate basins using the D-Infinity algorithm.
"""

import json

import numpy as np

from config import Config
from utils.paths import BASINS_DIR, DINF_BASIN_SUF

from ..polygoniser import polygonise_features_parallel
from ..shared_bd_helpers import flood_fill_upstream, load_geotiffs
from .dinf_bd_helpers import (
    build_reverse_adjacency_dinf,
    cluster_outlets,
    identify_outlets_dinf,
    pick_representative_outlets,
)


def delineate_dinf_basins(recs1, recs2, acc_tif, dem_name: str, config: Config):
    """
    Delineate a basin using a given D-algorithm flow-direction and accumulation GeoTIFFs.
    """

    print("\n[Delineator]: Delineating D-Infinity basins...")

    # Load flow accumulation GeoTIFF data
    accumulations, transform, crs, mask, nodata = load_geotiffs(acc_tif)

    # Print accumulation range
    acc_min = np.nanmin(accumulations[accumulations > 0])
    acc_max = np.nanmax(accumulations[accumulations > 0])
    print(f"[Delineator]: Accumulation range: {acc_min} – {acc_max}")

    # Get the receiver arrays
    r1_rows, r1_cols, _ = recs1
    r2_rows, r2_cols, _ = recs2

    # Dimensions of the accumulations array
    nrows, ncols = accumulations.shape

    # Identify outlet cells
    all_outlets = identify_outlets_dinf(r1_rows, r1_cols, r2_rows, r2_cols, accumulations, mask)

    # Cluster outlets
    clustered_outlets = cluster_outlets(all_outlets, nrows, ncols)

    # Pick representative outlets from clusters
    outlets, endorheic_count = pick_representative_outlets(clustered_outlets, accumulations, nodata)

    # Unpack the tuples into separate lists
    outlet_indices, outlet_max_accs = zip(*outlets) if outlets else ([], [])

    # If no outlets found, exit early
    if not outlet_indices:
        raise ValueError("[Delineator]: No outlets found.")

    # Print outlet information
    print(f"[Delineator]: Found {len(outlet_indices)} outlets")
    print(f"[Delineator]: [{endorheic_count} / {len(outlet_indices)}] endorheic basins")
    print(f"[Delineator]: Mapping {len(outlet_indices)} basins...")

    # Build reverse adjacency
    upstream = build_reverse_adjacency_dinf(nrows, ncols, r1_rows, r1_cols, r2_rows, r2_cols, mask)

    # Flood-fill upstream
    labels = flood_fill_upstream(nrows, ncols, upstream, list(outlet_indices))

    # Polygonise features
    geojson = polygonise_features_parallel(
        labels, transform, crs, accumulations, list(outlet_indices), ncols, outlet_max_accs=list(outlet_max_accs)
    )

    # Ensure output directory exists
    BASINS_DIR.mkdir(parents=True, exist_ok=True)

    # Define output GeoJSON path
    basin_geojson = BASINS_DIR / f"{dem_name}{DINF_BASIN_SUF}"

    # Write output
    with open(basin_geojson, "w") as f:
        json.dump(geojson, f)

    # Print summary
    print(f"[Delineator]: D-Infinity basins delineated and saved to:\n   - {basin_geojson}\n")

    return basin_geojson
