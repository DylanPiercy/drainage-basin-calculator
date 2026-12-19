"""Coordinate DEM preparation and drainage basin processing."""

import time
from pathlib import Path
from typing import Literal

import numpy as np
import rasterio

from config import Config

# TODO: Implement imported data processing functions
from data_processing import fill_dem, stitch_vrt  # type: ignore

DAlgorithm = Literal["d8", "dinf"]


def prepare_dem(
    config: Config,
    dataset_key: str,
    *,
    reprocess: bool = False,
) -> Path:
    """Reuse a filled DEM or materialise the regional VRT and fill depressions.

    The selected dataset and work directories must already be validated
    and initialised by the caller.
    """
    stitched_dem = config.stitched_dem_path(key=dataset_key)
    filled_dem = config.filled_dem_path(key=dataset_key)

    if filled_dem.is_file() and not reprocess:
        print(f"[DBC]: Using existing filled DEM: {filled_dem}")
        return filled_dem

    if reprocess or not stitched_dem.is_file():
        start_time = time.perf_counter()
        stitch_vrt(config.vrt_path(key=dataset_key), stitched_dem, config=config)

        if not stitched_dem.is_file():
            raise RuntimeError(f"Stitching did not produce {stitched_dem}")

        elapsed = time.perf_counter() - start_time
        print(f"[DBC]: Stitching completed in {elapsed:.2f} seconds.")
    else:
        print(f"[DBC]: Using existing stitched DEM: {stitched_dem}")

    start_time = time.perf_counter()
    fill_dem(stitched_dem, filled_dem, config=config)

    if not filled_dem.is_file():
        raise RuntimeError(f"Depression filling did not produce {filled_dem}")

    elapsed = time.perf_counter() - start_time
    print(f"[DBC]: Filling completed in {elapsed:.2f} seconds.")

    return filled_dem


def count_valid_cells(dem_path: Path) -> int:
    """Count valid raster cells in windows rather than loading the entire DEM."""
    valid_cells = 0

    with rasterio.open(dem_path) as src:
        for _, window in src.block_windows(1):
            valid_cells += int(np.count_nonzero(src.read_masks(1, window=window)))

    return valid_cells


def run_d_algorithm(
    config: Config,
    dem_path: Path,
    algorithm: DAlgorithm,
    dataset_key: str,
) -> None:
    """Compute flow, delineate basins and generate the master map.

    The downstream interfaces will receive Config in their migration steps.
    """
    from d_algorithms import compute_d_alg
    from delineation import delineate_d8_basins, delineate_dinf_basins
    from mapping import create_master_map

    region_name = config.get_dataset(key=dataset_key).key

    # Compute flow direction and accumulation.
    start_time = time.perf_counter()
    direction, accumulation, receivers1, receivers2 = compute_d_alg(dem_path, algorithm, config)
    elapsed = time.perf_counter() - start_time
    print(f"[DBC]: {algorithm.upper()} processing completed in {elapsed:.2f} seconds.")

    # Delineate basins using the corresponding flow algorithm.
    start_time = time.perf_counter()
    delineate_basins = delineate_d8_basins if algorithm == "d8" else delineate_dinf_basins

    try:
        basins = delineate_basins(receivers1, receivers2, accumulation, region_name, config)
    except ValueError as exc:
        # Retain the ability to generate flow maps when no outlets are found.
        if str(exc) != "[Delineator]: No outlets found.":
            raise
        print(f"[DBC]: {exc}")
        basins = None

    elapsed = time.perf_counter() - start_time
    print(f"[DBC]: Basin delineation completed in {elapsed:.2f} seconds.")

    # Generate the master map
    start_time = time.perf_counter()
    create_master_map(
        dem_path=dem_path,
        dir_path=direction,
        acc_path=accumulation,
        basins_path=basins,
        method=algorithm,
        config=config,
    )
    elapsed = time.perf_counter() - start_time
    print(f"[DBC]: Map creation completed in {elapsed:.2f} seconds.")
