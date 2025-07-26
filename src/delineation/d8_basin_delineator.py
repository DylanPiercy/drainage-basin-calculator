"""
d8_basin_delineator.py
~ D8 Basin Delineator
This module contains the main function for the D8 Basin Delineator.
"""
import json
import numpy as np

from utils.paths import BASINS_DIR, D8_BASIN_SUF
from .d8_bd_helpers import (load_geotiffs, reconstruct_receivers, identify_outlets,
                            build_reverse_adjacency, flood_fill_upstream)
from .polygoniser import polygonise_features_parallel


def delineate_d8_basin(dir_tif, acc_tif, dem_name):
    """
    Delineate a basin using precomputed flow-direction and flow-accumulation TIFFs.
    """
    print("\n[Delineator]: Delineating D8 basins...")
    print(f"[Delineator]: Delineating from provided files:\n   - {dir_tif}\n   - {acc_tif}")

    # Load direction and accumulation arrays
    try:
        dir_dem, acc_dem, nodata, transform, crs, mask = load_geotiffs(dir_tif, acc_tif)
    except ValueError as e:
        raise ValueError(f"[Delineator]: ERROR - Failed to load geotiffs - {e}")

    # Print accumulation range
    print(f"[Delineator]: Accumulation range: {np.nanmin(acc_dem[acc_dem != nodata])} – {np.nanmax(acc_dem[acc_dem != nodata])}")

    # Reconstruct receivers & weights
    r_rows, r_cols = reconstruct_receivers(dir_dem)

    # Identify outlets
    outlets = identify_outlets(dir_dem, acc_dem, mask)

    # If no outlets found, exit early
    if not outlets:
        raise ValueError("[Delineator]: No outlets found. Exiting...")

    print(f"[Delineator]: Found {len(outlets)} outlets, mapping {len(outlets)} basins...")

    # Dimensions of the direction array
    nrows, ncols = dir_dem.shape

    # Build reverse adjacency
    upstream = build_reverse_adjacency(nrows, ncols, r_rows, r_cols, mask)

    # Flood-fill upstream
    labels = flood_fill_upstream(nrows, ncols, upstream, outlets)

    # Polygonise features
    geojson = polygonise_features_parallel(labels, transform, crs, acc_dem, outlets, ncols)

    # Ensure output directory exists
    BASINS_DIR.mkdir(parents=True, exist_ok=True)

    # Define output GeoJSON path
    basin_geojson = BASINS_DIR / f"{dem_name}{D8_BASIN_SUF}"

    # Write output
    with open(basin_geojson, 'w') as f:
        json.dump(geojson, f)

    # Print summary
    print(f"[Delineator]: D8 basins delineated and saved to:\n   - {basin_geojson}\n")

    return basin_geojson
