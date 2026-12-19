"""
d8_basin_delineator.py
~ D8 Basin Delineator
This module contains the main function to delineate basins using the D8 algorithm.
"""

import json
from pathlib import Path

import numpy as np

from config import Config
from utils.paths import BASINS_DIR, D8_BASIN_SUF

from ..polygoniser import polygonise_features_parallel
from ..shared_bd_helpers import flood_fill_upstream, load_geotiffs
from .d8_bd_helpers import build_reverse_adjacency_d8, identify_outlets_d8


def delineate_d8_basins(r_rows: np.ndarray, r_cols: np.ndarray, acc_tif: Path, dem_name: str, config: Config):
    """
    Delineate a basin using the D8 computed flow-direction and accumulation values.
    """
    print("\n[Delineator]: Delineating D8 basins...")

    # Load flow accumulation GeoTIFF data
    accumulations, transform, crs, mask, nodata = load_geotiffs(acc_tif)

    # Print accumulation range
    acc_min = np.nanmin(accumulations[accumulations > 0])
    acc_max = np.nanmax(accumulations[accumulations > 0])
    print(f"[Delineator]: Accumulation range: {acc_min} – {acc_max}")

    # Identify outlet cells
    outlets, endorheic_count = identify_outlets_d8(r_rows, r_cols, accumulations, mask, nodata)

    # If no outlets found, exit early
    if not outlets:
        raise ValueError("[Delineator]: No outlets found.")

    # Print outlet information
    print(f"[Delineator]: Found {len(outlets)} outlets.")
    print(f"[Delineator]: [{endorheic_count} / {len(outlets)}] are endorheic basins.")
    print(f"[Delineator]: Mapping {len(outlets)} basins...")

    # Dimensions of the accumulations array
    nrows, ncols = accumulations.shape

    # Build reverse adjacency
    upstream = build_reverse_adjacency_d8(nrows, ncols, r_rows, r_cols, mask)

    # Flood-fill upstream
    labels = flood_fill_upstream(nrows, ncols, upstream, outlets)

    # Polygonise features
    geojson = polygonise_features_parallel(labels, transform, crs, accumulations, outlets, ncols)

    # Ensure output directory exists
    BASINS_DIR.mkdir(parents=True, exist_ok=True)

    # Define output GeoJSON path
    basin_geojson = BASINS_DIR / f"{dem_name}{D8_BASIN_SUF}"

    # Write output
    with open(basin_geojson, "w") as f:
        json.dump(geojson, f)

    # Print summary
    print(f"[Delineator]: D8 basins delineated and saved to:\n   - {basin_geojson}\n")

    return basin_geojson
