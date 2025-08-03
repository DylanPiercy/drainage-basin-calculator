"""
basin_delineator.py
~ Basin Delineator for a given D-Algorithm
This module contains the main function for the Basin Delineator.
"""
import json
import numpy as np

from pathlib import Path

from utils.paths import BASINS_DIR, D8_BASIN_SUF, DINF_BASIN_SUF
from .shared_bd_helpers import load_geotiffs, flood_fill_upstream
from .polygoniser import polygonise_features_parallel


def delineate_basins(dir_tif: Path, acc_tif: Path, dem_name: str, d_algorithm: str):
    """
    Delineate a basin using a given D-algorithm flow-direction and accumulation GeoTIFFs.
    """

    if d_algorithm == "d8":
        alg_name = "D8"
    elif d_algorithm == "dinf":
        alg_name = "D-Infinity"
    else:
        raise ValueError(f"[Delineator]: Unsupported D-Algorithm: {d_algorithm}. Supported algorithms are 'd8' and 'dinf'.")

    print(f"\n[Delineator]: Delineating {alg_name} basins...")
    print(f"[Delineator]: Delineating from provided files:\n   - {dir_tif}\n   - {acc_tif}")

    # Load direction and accumulation arrays
    try:
        dir_dem, acc_dem, nodata, transform, crs, mask = load_geotiffs(dir_tif, acc_tif)
    except ValueError as e:
        raise ValueError(f"[Delineator]: ERROR - Failed to load geotiffs - {e}")

    # Print accumulation range
    print(f"[Delineator]: Accumulation range: {np.nanmin(acc_dem[acc_dem > 0])} – {np.nanmax(acc_dem[acc_dem > 0])}")

    # Reconstruct primary & secondary receivers
    if d_algorithm == "d8":
        from .d8_bd_helpers import reconstruct_receivers_d8
        r_rows, r_cols = reconstruct_receivers_d8(dir_dem)
    elif d_algorithm == "dinf":
        from .dinf_bd_helpers import reconstruct_receivers_dinf
        r1_rows, r1_cols, r2_rows, r2_cols = reconstruct_receivers_dinf(dir_dem)

    # Identify outlet cells
    if d_algorithm == "d8":
        from .d8_bd_helpers import identify_outlets_d8
        outlets = identify_outlets_d8(dir_dem, acc_dem, mask)
    elif d_algorithm == "dinf":
        from .dinf_bd_helpers import identify_outlets_dinf
        outlets = identify_outlets_dinf(dir_dem, acc_dem, mask, r1_rows, r1_cols, r2_rows, r2_cols) # type: ignore
    
    # If no outlets found, exit early
    if not outlets:
        raise ValueError("[Delineator]: No outlets found. Exiting...")

    print(f"[Delineator]: Found {len(outlets)} outlets, mapping {len(outlets)} basins...")

    # Dimensions of the direction array
    nrows, ncols = dir_dem.shape

    # Build reverse adjacency
    if d_algorithm == "d8":
        from .d8_bd_helpers import build_reverse_adjacency_d8
        upstream = build_reverse_adjacency_d8(nrows, ncols, r_rows, r_cols, mask) # type: ignore
    elif d_algorithm == "dinf":
        from .dinf_bd_helpers import build_reverse_adjacency_dinf
        upstream = build_reverse_adjacency_dinf(nrows, ncols, r1_rows, r1_cols, r2_rows, r2_cols, mask) # type: ignore

    # Flood-fill upstream
    labels = flood_fill_upstream(nrows, ncols, upstream, outlets)

    # Polygonise features
    geojson = polygonise_features_parallel(labels, transform, crs, acc_dem, outlets, ncols)

    # Ensure output directory exists
    BASINS_DIR.mkdir(parents=True, exist_ok=True)

    # Define output GeoJSON path
    if d_algorithm == "d8":
        basin_geojson = BASINS_DIR / f"{dem_name}{D8_BASIN_SUF}"
    elif d_algorithm == "dinf":
        basin_geojson = BASINS_DIR / f"{dem_name}{DINF_BASIN_SUF}"

    # Write output
    with open(basin_geojson, 'w') as f:
        json.dump(geojson, f)

    # Print summary
    print(f"[Delineator]: {alg_name} basins delineated and saved to:\n   - {basin_geojson}\n")

    return basin_geojson
