"""Fill depressions in stitched, ocean-masked DEMs using RichDEM."""

from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import rasterio

from config import Config

from .df_helpers import richdem_fill


def _validate_filled_dem(dem_path: Path, out_path: Path) -> None:
    """Verify the filled raster retains the input grid and NoData mask."""
    if not out_path.is_file():
        raise RuntimeError(f"[Depression Filler]: Filled DEM was not created: {out_path}")

    with rasterio.open(dem_path) as dem, rasterio.open(out_path) as filled:
        if (
            filled.count != 1
            or filled.shape != dem.shape
            or filled.crs != dem.crs
            or not filled.transform.almost_equals(dem.transform, precision=1e-9)
        ):
            raise ValueError("[Depression Filler]: Filled DEM does not match the input raster grid.")

        # Keep NoData distinct from valid flow directions and NaN self-receivers.
        nodata = filled.nodata
        if nodata is None or not np.isfinite(nodata) or nodata >= 0:
            raise ValueError("[Depression Filler]: Filled DEM must define a finite negative NoData value.")

        # Check that filling has not changed the ocean or regional NoData mask.
        for _, window in dem.block_windows(1):
            filled_mask = filled.read_masks(1, window=window)
            if not np.array_equal(dem.read_masks(1, window=window), filled_mask):
                raise ValueError("[Depression Filler]: Filled DEM does not preserve the input NoData mask.")

            # Verify the raster mask agrees exactly with its stored NoData values.
            values = filled.read(1, window=window)
            if not np.array_equal(filled_mask == 0, values == nodata):
                raise ValueError("[Depression Filler]: Filled DEM contains inconsistent NoData values.")

            # Reject NaN or infinite elevations before downstream flow calculations.
            if not np.isfinite(values).all():
                raise ValueError("[Depression Filler]: Filled DEM contains non-finite elevations.")


def fill_dem(dem_path: Path, out_path: Path, *, config: Config) -> Path:
    """Fill a stitched DEM and save a separate validated filled GeoTIFF."""
    print(f"\n[Depression Filler]: Processing {dem_path.name}...")

    # Use absolute paths for the external RichDEM process.
    dem_path = dem_path.resolve()
    out_path = out_path.resolve()

    if dem_path == out_path:
        raise ValueError("[Depression Filler]: Input and output DEM paths must differ.")

    with rasterio.open(dem_path) as dem:
        if dem.tags().get("ocean_mask_status") != "complete":
            raise ValueError("[Depression Filler]: Ocean masking must be completed before filling.")

        if dem.nodata is None:
            raise ValueError("[Depression Filler]: Input DEM must define NoData.")

    # Keep the stitched DEM and any existing filled DEM intact until filling succeeds.
    with TemporaryDirectory(prefix="fill_", dir=out_path.parent) as tmpdir:
        temporary_path = Path(tmpdir) / out_path.name

        richdem_fill(dem_path, temporary_path, config=config)

        start = perf_counter()
        _validate_filled_dem(dem_path, temporary_path)
        print(f"[Depression Filler]: Final DBC raster validation completed in {perf_counter() - start:.2f} seconds.")
        temporary_path.replace(out_path)

    print(f"[Depression Filler]: Filled DEM saved to: {out_path}")
    return out_path
