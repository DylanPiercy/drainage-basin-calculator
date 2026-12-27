"""
df_helpers.py
~ Depression Filler Helpers
Run RichDEM's tiled Parallel Priority-Flood and assemble its output.
"""

import os
import shutil
import subprocess
from pathlib import Path

import numpy as np
import rasterio
from rasterio.profiles import Profile
from rasterio.windows import Window

from config import Config

from .flat_resolver import _validate_gradients, resolve_flats


def _tile_size(length: int, target: int) -> int:
    """Avoid a final tile smaller than RichDEM's 100-cell minimum."""
    while length % target in range(1, 100):
        target += 1
    return target


def _run_richdem(dem_path: Path, tile_dir: Path, width: int, height: int, config: Config) -> None:
    """Run RichDEM without retaining tile data in memory between passes."""
    executable = config.paths.richdem_executable
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise RuntimeError(f"[Depression Filler]: Compile the RichDEM submodule first: {executable}")

    mpirun = shutil.which("mpirun")
    if mpirun is None:
        raise RuntimeError("[Depression Filler]: Install Open MPI first.")

    args = [
        mpirun,
        "--oversubscribe",
        "-n",
        str(config.processing.workers + 1),  # One master plus configured workers.
        str(executable),
        "one",
        "@evict",
        str(dem_path),
        str(tile_dir / "filled-%n.tif"),
        "-w",
        str(width),
        "-h",
        str(height),
    ]

    # Limit GDAL's cache per MPI process; do not allow nested OpenMP workers.
    env = os.environ.copy()
    env["GDAL_CACHEMAX"] = str(max(1, config.processing.raster_window_mb // (config.processing.workers + 1)))
    env["OMP_NUM_THREADS"] = "1"
    print(f"[Depression Filler]: Filling depressions in {dem_path.name} using RichDEM...")
    result = subprocess.run(args, cwd=tile_dir, env=env, check=False)

    if result.returncode != 0:
        message = (
            f"[Depression Filler]: RichDEM failed (exit code {result.returncode}). "
            "If an MPI worker was killed, check system logs for insufficient RAM."
        )
        raise RuntimeError(message)


def _resolve_flats_richdem(
    elevations: np.memmap, nodata: float, tile_dir: Path, profile: Profile, config: Config
) -> np.memmap:
    """Resolve flats via RichDEM's standalone GeoTIFF executable."""
    input_path = tile_dir / "flat_input.tif"
    resolved_path = tile_dir / "flat_resolved.tif"
    native_profile = profile.copy()
    native_profile.update(dtype="float64", compress="none", BIGTIFF="IF_SAFER")

    # Materialise the ungraded elevations as a Float64 GeoTIFF for RichDEM.
    with rasterio.open(input_path, "w", **native_profile) as ungraded:
        for _, window in ungraded.block_windows(1):
            r, c = int(window.row_off), int(window.col_off)
            ungraded.write(elevations[r : r + int(window.height), c : c + int(window.width)], 1, window=window)

    # Float64 elevations, Int64 labels and masks, and Int8 flat indicators.
    minimum_ram = elevations.size * 25 / 1024**3
    print(f"[Flat Resolver]: RichDEM requires at least {minimum_ram:.2f} GiB of RAM, plus queues and overhead.")
    env = os.environ.copy()
    env["GDAL_CACHEMAX"] = str(config.processing.raster_window_mb)
    env["OMP_NUM_THREADS"] = str(config.processing.workers)
    result = subprocess.run(
        [
            str(config.paths.richdem_flat_executable),
            str(input_path),
            str(resolved_path),
            "--zero-increment",
            "1e-12",
        ],
        cwd=tile_dir,
        env=env,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"[Flat Resolver]: RichDEM failed (exit code {result.returncode}). "
            "If killed, check system logs for insufficient RAM."
        )
    if not resolved_path.is_file():
        raise RuntimeError("[Flat Resolver]: RichDEM did not create a resolved DEM.")

    # Retain the existing disk-backed gradient validation, without changing the
    # original elevations or holding the resolved raster entirely in RAM.
    print("[Flat Resolver]: Validating drainage gradients...")
    with rasterio.open(input_path) as ungraded, rasterio.open(resolved_path) as filled:
        if (
            filled.count != 1
            or filled.dtypes != ("float64",)
            or filled.shape != elevations.shape
            or filled.crs != ungraded.crs
            or not filled.transform.almost_equals(ungraded.transform, precision=1e-9)
            or filled.nodata != nodata
        ):
            raise ValueError("[Flat Resolver]: RichDEM output does not match the input DEM grid or NoData.")

        resolved = np.memmap(tile_dir / "resolved.dat", mode="w+", dtype=np.float64, shape=elevations.shape)
        for _, window in ungraded.block_windows(1):
            r, c = int(window.row_off), int(window.col_off)
            region = (slice(r, r + int(window.height)), slice(c, c + int(window.width)))
            original = elevations[region]
            values = filled.read(1, window=window)
            if (
                not np.isfinite(values).all()
                or not np.array_equal(values == nodata, original == nodata)
                or np.any(values < original)
            ):
                raise ValueError("[Flat Resolver]: RichDEM altered NoData or lowered terrain.")
            resolved[region] = values

    if not _validate_gradients(elevations, resolved, nodata):
        raise RuntimeError("[Flat Resolver]: RichDEM flat resolution could not preserve drainage gradients.")
    resolved.flush()
    input_path.unlink()
    resolved_path.unlink()
    return resolved


def richdem_fill(dem_path: Path, out_path: Path, *, config: Config) -> None:
    """Fill the entire DEM across tile boundaries, then resolve flats."""
    if config.processing.flat_resolver == "richdem":
        executable = config.paths.richdem_flat_executable
        if not executable.is_file() or not os.access(executable, os.X_OK):
            raise RuntimeError(f"[Flat Resolver]: Compile the RichDEM flat resolver first: {executable}")

    tile_dir = out_path.parent / "richdem"
    tile_dir.mkdir()

    with rasterio.open(dem_path) as dem:
        shape = dem.shape
        # Reserve space for the native tiles, disk-backed arrays and Float64 output.
        required = max(100, dem.height) * max(100, dem.width) * 40 + 64 * 1024**2
        if shutil.disk_usage(tile_dir).free < required:
            raise RuntimeError(f"[Depression Filler]: Allow at least {required / 1024**3:.1f} GiB of free disk space.")
        nodata = dem.nodata
        if nodata is None or not np.isfinite(nodata) or nodata >= 0:
            raise ValueError("[Depression Filler]: Expected finite negative NoData.")
        # RichDEM must be given a numerical marker below every valid elevation.
        for _, window in dem.block_windows(1):
            values = dem.read(1, window=window)
            valid = dem.read_masks(1, window=window) != 0
            if not np.isfinite(values).all() or not np.array_equal(~valid, values == nodata):
                raise ValueError("[Depression Filler]: Input DEM has inconsistent NoData.")
            if np.any(values[valid] <= nodata):
                raise ValueError("[Depression Filler]: NoData must be below all valid elevations.")

        # The native executable requires both dimensions to be >= 100.
        input_path = dem_path
        rows, cols = max(100, dem.height), max(100, dem.width)
        if (rows, cols) != shape:
            input_path = tile_dir / "padded.tif"
            profile = dem.profile.copy()
            profile.update(height=rows, width=cols)
            with rasterio.open(input_path, "w", **profile) as padded:
                for _, window in padded.block_windows(1):
                    padded.write(dem.read(1, window=window, boundless=True, fill_value=nodata), 1, window=window)

    width = _tile_size(cols, config.processing.richdem_tile_size)
    height = _tile_size(rows, config.processing.richdem_tile_size)
    _run_richdem(input_path, tile_dir, width, height, config)

    # Read each completed tile into a disk-backed elevation array, not a RAM mosaic.
    with rasterio.Env(GDAL_CACHEMAX=config.processing.raster_window_mb * 1024**2), rasterio.open(dem_path) as dem:
        elevations = np.memmap(tile_dir / "elevations.dat", mode="w+", dtype=np.float64, shape=shape)
        for y, row in enumerate(range(0, rows, height)):
            for x, col in enumerate(range(0, cols, width)):
                tile_path = tile_dir / f"filled-{x}_{y}.tif"
                tile_rows, tile_cols = min(height, rows - row), min(width, cols - col)
                window = Window.from_slices(
                    (row, min(row + tile_rows, dem.height)),
                    (col, min(col + tile_cols, dem.width)),
                )
                with rasterio.open(tile_path) as tile:
                    if (
                        tile.shape != (tile_rows, tile_cols)
                        or tile.crs != dem.crs
                        or not tile.transform.almost_equals(dem.window_transform(window), precision=1e-9)
                        or tile.nodata != nodata
                    ):
                        raise ValueError(f"[Depression Filler]: Invalid RichDEM tile: {tile_path.name}")
                    values = tile.read(
                        1,
                        window=Window.from_slices(
                            (0, int(window.height)),
                            (0, int(window.width)),
                        ),
                    )
                    original = dem.read(1, window=window)
                    valid = original != nodata
                    if (
                        not np.array_equal(values == nodata, ~valid)
                        or not np.isfinite(values).all()
                        or np.any(values[valid] < original[valid])
                    ):
                        raise ValueError(
                            f"[Depression Filler]: RichDEM altered NoData or lowered terrain: {tile_path.name}"
                        )
                    elevations[row : row + int(window.height), col : col + int(window.width)] = values
                tile_path.unlink()

        elevations.flush()
        # Float64 preserves small gradients needed by D8 and D-Infinity.
        profile = dem.profile.copy()
        profile.update(dtype="float64", compress=config.processing.compression, BIGTIFF="IF_SAFER")

        print(f"[Depression Filler]: Resolving flat surfaces using {config.processing.flat_resolver}...")
        if config.processing.flat_resolver == "richdem":
            resolved = _resolve_flats_richdem(elevations, nodata, tile_dir, profile, config)
        else:
            resolved = resolve_flats(elevations, nodata, tile_dir)
        with rasterio.open(out_path, "w", **profile) as filled:
            for _, window in filled.block_windows(1):
                r, c = int(window.row_off), int(window.col_off)
                filled.write(resolved[r : r + int(window.height), c : c + int(window.width)], 1, window=window)
            filled.update_tags(
                **(dem.tags() | {"depression_filler": "richdem", "flat_resolver": config.processing.flat_resolver})
            )
        del resolved, elevations
