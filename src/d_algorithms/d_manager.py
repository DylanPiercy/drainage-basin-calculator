"""
d_manager.py
~ D-Algorithm Manager
This module contains the main function to run a D-Algorithm.
"""

from pathlib import Path

import numpy as np
import rasterio
from pyproj import Geod

from config import Config
from d_algorithms.d_utils import read_dem, setup_output_dirs, write_tiff


def _calculate_cell_dimensions(transform, crs, nrows: int) -> tuple[np.ndarray, np.ndarray]:
    """Calculate WGS84 pixel width and height in metres for each raster row."""
    if crs is None or crs.to_epsg() != 4326:
        raise ValueError("Flow direction requires a WGS84 geographic raster (EPSG:4326).")

    if transform.b != 0 or transform.d != 0 or transform.a <= 0 or transform.e >= 0:
        raise ValueError("Flow direction requires a north-up, unrotated raster.")

    geod = Geod(ellps="WGS84")
    north = transform.f + np.arange(nrows, dtype=np.float64) * transform.e
    south = north + transform.e
    centre = (north + south) / 2
    longitude = np.full(nrows, transform.c + transform.a / 2)

    _, _, widths = geod.inv(longitude, centre, longitude + transform.a, centre)
    _, _, heights = geod.inv(longitude, north, longitude, south)

    if not (np.all(np.isfinite(widths) & (widths > 0)) and np.all(np.isfinite(heights) & (heights > 0))):
        raise ValueError("Raster has invalid physical pixel dimensions.")

    return widths, heights


def compute_d_alg(in_dem: Path, d_algorithm: str, config: Config) -> tuple:
    """
    Main function to compute a chosen D-Algorithm flow direction and accumulation
    and save the results as GeoTIFFs.
    """
    # Get the tile name from the input DEM path
    tile_name = in_dem.name

    # Determine the algorithm code and name based on the d_algorithm parameter
    if d_algorithm == "d8":
        code = "D8"
        name = code
    elif d_algorithm == "dinf":
        code = "DINF"
        name = "D-Infinity"
    else:
        raise ValueError(f"[D-Manager]: ERROR - Unknown D-Algorithm: {d_algorithm}, use d8 or dinf")

    print(f"\n[{code}]: Starting {name} flow algorithm for tile -> {tile_name}")

    # Resolve configured output paths
    dir_tif, acc_tif = setup_output_dirs(in_dem.stem, d_algorithm, config=config)

    # Read the input DEM
    dem, nodata, transform, profile, mask = read_dem(in_dem)
    cellsize_x, cellsize_y = _calculate_cell_dimensions(transform, profile["crs"], dem.shape[0])

    # Compute D-Algorithm flow direction
    print(f"[{code}]: Computing {name} flow direction for tile -> {tile_name}")
    if d_algorithm == "d8":
        from .d_8 import calc_flow_direction_d8

        angles, r_rows, r_cols = calc_flow_direction_d8(dem, nodata, cellsize_x, cellsize_y)
    elif d_algorithm == "dinf":
        from .d_infinity import calc_flow_direction_dinf

        angles, recs1, recs2 = calc_flow_direction_dinf(dem, mask, nodata, cellsize_x, cellsize_y)
    print(f"[{code}]: {name} flow direction calculated for tile -> {tile_name}")

    # Count self-receivers (NaN angles - potential outlets)
    total_angles = np.sum(angles != nodata)
    nan_count = np.sum(np.isnan(angles))
    print(f"[{code}]: [{nan_count} / {total_angles}] cells are potential outlets (self-receivers)")

    # Compute D-Algorithm flow accumulation
    print(f"[{code}]: Computing {name} flow accumulation for tile -> {tile_name}")
    if d_algorithm == "d8":
        from .d_8 import calc_flow_accumulation_d8

        accumulations = calc_flow_accumulation_d8(dem, mask, nodata, r_rows, r_cols)  # type: ignore
    elif d_algorithm == "dinf":
        from .d_infinity import calc_flow_accumulation_dinf

        accumulations = calc_flow_accumulation_dinf(dem, mask, nodata, recs1, recs2)  # type: ignore
    print(f"[{code}]: {name} flow accumulation calculated for tile -> {tile_name}")

    # Write the results to GeoTIFFs
    print(f"[{code}]: Writing {name} output GeoTIFFs for tile -> {tile_name}")
    write_tiff(dir_tif, angles, profile, rasterio.float32, nodata, code)
    write_tiff(acc_tif, accumulations, profile, rasterio.float64, nodata, code)

    print(f"[{code}]: {name} completed for tile -> {tile_name}\n")

    if d_algorithm == "d8":
        return dir_tif, acc_tif, r_rows, r_cols  # type: ignore
    elif d_algorithm == "dinf":
        return dir_tif, acc_tif, recs1, recs2  # type: ignore
