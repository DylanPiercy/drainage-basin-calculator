"""Apply Copernicus Water Body Masks to stitched DEMs."""

from pathlib import Path

import numpy as np
import rasterio

from config import Config

# WBM classifications: 0 = land, 1 = ocean, 2 = lake, 3 = river.
# Values outside this range are unknown, including the NoData value of 255.
OCEAN = 1
OCEAN_MASK_STATUS = "ocean_mask_status"


def apply_ocean_mask(dem_path: Path, wbm_path: Path, *, config: Config) -> None:
    """Mask ocean cells in place, preserving all other DEM elevations."""
    cache_bytes = config.processing.raster_window_mb * 1024**2
    masked_cells = 0
    unknown_cells = 0

    with (
        rasterio.Env(GDAL_CACHEMAX=cache_bytes),
        rasterio.open(wbm_path) as wbm,
    ):
        # Validate the raster grids before modifying the stitched DEM.
        with rasterio.open(dem_path, "r+") as dem:
            if dem.count != 1 or wbm.count != 1:
                raise ValueError("[Ocean Masker]: Expected single-band DEM and WBM rasters.")

            if (
                dem.shape != wbm.shape
                or dem.crs is None
                or dem.crs != wbm.crs
                or not dem.transform.almost_equals(wbm.transform, precision=1e-12)
            ):
                raise ValueError("[Ocean Masker]: The DEM and WBM grids are not aligned.")

            nodata = dem.nodata
            if nodata is None:
                raise ValueError("[Ocean Masker]: Stitched DEM must define a NoData value.")

            if wbm.nodata in (0, 1, 2, 3):
                raise ValueError("[Ocean Masker]: WBM NoData conflicts with a valid classification.")

            status = dem.tags().get(OCEAN_MASK_STATUS, "pending")

            if status == "complete":
                print(f"[Ocean Masker]: Using previously masked DEM: {dem_path.name}")
                return

            if status == "processing":
                print("[Ocean Masker]: Resuming incomplete ocean masking.")

            # Close the dataset to persist the processing flag before changing any pixels.
            dem.update_tags(ocean_mask_status="processing")

        print(f"\n[Ocean Masker]: Applying water body mask to {dem_path.name}...")

        # Process the existing GeoTIFF in its native blocks to minimise RAM usage.
        # Reapplying the same mask is safe if a previous run was interrupted.
        with rasterio.open(dem_path, "r+") as dem:
            for _, window in dem.block_windows(1):
                elevations = dem.read(1, window=window, masked=True)
                classes = wbm.read(1, window=window, masked=True)

                dem_missing = np.ma.getmaskarray(elevations)
                wbm_missing = np.ma.getmaskarray(classes)
                unknown = wbm_missing | (classes.data < 0) | (classes.data > 3)

                # Report unknown classifications, but do not interpret them as ocean.
                valid_elevations = ~dem_missing & np.isfinite(elevations.data)
                unknown_cells += int(np.count_nonzero(unknown & valid_elevations))

                # Mask only ocean cells not already marked as NoData.
                ocean = ~unknown & (classes.data == OCEAN) & ~dem_missing
                if ocean.any():
                    elevations.data[ocean] = nodata
                    dem.write(elevations.data, 1, window=window)
                    masked_cells += int(np.count_nonzero(ocean))

        # Only mark completion after the modified raster has been closed successfully.
        with rasterio.open(dem_path, "r+") as dem:
            dem.update_tags(ocean_mask_status="complete")

    print(f"[Ocean Masker]: Masked {masked_cells:,} additional ocean cells.")

    if unknown_cells:
        print(f"[Ocean Masker]: WARNING - {unknown_cells:,} valid DEM cells have unknown WBM classifications.")
