"""Coordinate DEM preparation and drainage basin processing."""

import time
from pathlib import Path
from typing import Literal

import numpy as np
import rasterio
from pyproj import Geod

from config import Config
from data_processing import apply_ocean_mask, stitch_vrt

DAlgorithm = Literal["d8", "dinf"]


def prepare_dem(
    config: Config,
    dataset_key: str,
    *,
    reprocess: bool = False,
) -> Path:
    """Reuse a filled DEM or stitch, mask and fill the regional DEM.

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
        stitch_vrt(config.dem_vrt_path(key=dataset_key), stitched_dem, config=config)

        if not stitched_dem.is_file():
            raise RuntimeError(f"Stitching did not produce {stitched_dem}")

        elapsed = time.perf_counter() - start_time
        print(f"[DBC]: Stitching completed in {elapsed:.2f} seconds.")
    else:
        print(f"[DBC]: Using existing stitched DEM: {stitched_dem}")

    # Apply the WBM in place, or reuse a successfully masked DEM.
    apply_ocean_mask(stitched_dem, config.wbm_vrt_path(dataset_key), config=config)

    # TODO: Implement the regional depression filler. Import it only after masking.
    from data_processing import fill_dem  # type: ignore

    start_time = time.perf_counter()
    fill_dem(stitched_dem, filled_dem, config=config)

    if not filled_dem.is_file():
        raise RuntimeError(f"Depression filling did not produce {filled_dem}")

    elapsed = time.perf_counter() - start_time
    print(f"[DBC]: Filling completed in {elapsed:.2f} seconds.")

    return filled_dem


def calculate_land_statistics(dem_path: Path) -> tuple[int, float, float | None, float | None]:
    """Calculate land coverage and elevation statistics from a geographic DEM."""
    valid_cells: int = 0
    area_m2: float = 0.0
    highest_elevation = -np.inf
    lowest_elevation = np.inf

    geod = Geod(ellps="WGS84")

    with rasterio.open(dem_path) as src:
        transform = src.transform

        if src.crs is None or src.crs.to_epsg() != 4326:
            raise ValueError("Expected a WGS84 geographic DEM (EPSG:4326).")

        if transform.b != 0 or transform.d != 0:
            raise ValueError("Rotated rasters are not supported.")

        # Calculate the geographical area of one pixel in each row.
        row_areas = np.empty(src.height, dtype=np.float64)

        for row in range(src.height):
            north = transform.f + row * transform.e
            south = north + transform.e

            area, _ = geod.polygon_area_perimeter(
                lons=[0, transform.a, transform.a, 0],
                lats=[north, north, south, south],
            )

            row_areas[row] = abs(area)

        # Process the DEM in windows to minimise RAM usage.
        for _, window in src.block_windows(1):
            data = src.read(1, window=window, masked=True)

            # Exclude NoData, NaN and infinite values.
            valid = ~np.ma.getmaskarray(data) & np.isfinite(data.data)

            if not valid.any():
                continue

            valid_cells += int(np.count_nonzero(valid))

            # Calculate the area covered by valid cells.
            row_counts = np.count_nonzero(valid, axis=1)
            row_start = int(window.row_off)
            row_end = row_start + int(window.height)

            area_m2 += float(np.dot(row_counts, row_areas[row_start:row_end]))

            # Calculate minimum and maximum elevations.
            elevations = data.data[valid]

            highest_elevation = max(highest_elevation, float(elevations.max()))
            lowest_elevation = min(lowest_elevation, float(elevations.min()))

    if valid_cells == 0:
        return 0, 0.0, None, None

    return valid_cells, area_m2 / 1_000_000, highest_elevation, lowest_elevation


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
    direction, accumulation, receivers1, receivers2 = compute_d_alg(dem_path, algorithm, config=config)
    elapsed = time.perf_counter() - start_time
    print(f"[DBC]: {algorithm.upper()} processing completed in {elapsed:.2f} seconds.")

    # Delineate basins using the corresponding flow algorithm.
    start_time = time.perf_counter()
    delineate_basins = delineate_d8_basins if algorithm == "d8" else delineate_dinf_basins

    try:
        basins = delineate_basins(receivers1, receivers2, accumulation, region_name, config=config)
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
