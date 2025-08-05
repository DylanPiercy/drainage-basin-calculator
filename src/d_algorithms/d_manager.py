"""
d_manager.py
~ D-Algorithm Manager
This module contains the main function to run a D-Algorithm.
"""
import rasterio
import numpy as np

from pathlib import Path

from d_algorithms.d_utils import setup_output_dirs, read_dem, write_tiff


def compute_d_alg(in_dem: Path, d_algorithm: str) -> tuple:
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

    # Setup output directories
    dir_tif, acc_tif = setup_output_dirs(in_dem.stem, d_algorithm)

    # Read the input DEM
    dem, nodata, transform, profile, mask = read_dem(in_dem)
    cellsize_x = transform.a
    cellsize_y = -transform.e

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

    # Count endorheic self-receivers
    endorheic_count = 0
    nrows, ncols = dem.shape
    for i in range(1, nrows - 1):
        for j in range(1, ncols - 1):
            if np.isnan(angles[i, j]):  # Self-receiving
                neighbours = dem[i-1:i+2, j-1:j+2]
                if np.all(neighbours != nodata):
                    endorheic_count += 1
    print(f"[{code}]: [{endorheic_count} / {nan_count}] potential outlets are endorheic outlets (self-receivers with no ocean neighbours)")

    # Compute D-Algorithm flow accumulation
    print(f"[{code}]: Computing {name} flow accumulation for tile -> {tile_name}")
    if d_algorithm == "d8":
        from .d_8 import calc_flow_accumulation_d8
        accumulations = calc_flow_accumulation_d8(dem, mask, nodata, r_rows, r_cols) # type: ignore
    elif d_algorithm == "dinf":
        from .d_infinity import calc_flow_accumulation_dinf
        accumulations = calc_flow_accumulation_dinf(dem, mask, nodata, recs1, recs2) # type: ignore
    print(f"[{code}]: {name} flow accumulation calculated for tile -> {tile_name}")

    # Write the results to GeoTIFFs
    print(f"[{code}]: Writing {name} output GeoTIFFs for tile -> {tile_name}")
    write_tiff(dir_tif, angles, profile, rasterio.float32, nodata, code)
    write_tiff(acc_tif, accumulations, profile, rasterio.float64, nodata, code)

    print(f"[{code}]: {name} completed for tile -> {tile_name}\n")

    if d_algorithm == "d8":
        return dir_tif, acc_tif, r_rows, r_cols  # type: ignore
    elif d_algorithm == "dinf":
        return dir_tif, acc_tif, recs1, recs2    # type: ignore
