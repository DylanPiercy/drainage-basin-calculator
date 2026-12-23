"""Materialise regional DEM VRTs as physical GeoTIFFs."""

from pathlib import Path
from tempfile import TemporaryDirectory

import rasterio
from rasterio.shutil import copy as copy_raster

from config import Config


def stitch_vrt(vrt_path: Path, out_path: Path, *, config: Config) -> Path:
    """Write a VRT mosaic to a tiled GeoTIFF without loading the entire raster into RAM."""
    print(f"\n[Stitcher]: Stitching {vrt_path.name}...")

    if not vrt_path.is_file():
        raise FileNotFoundError(f"[Stitcher]: VRT not found: {vrt_path}")

    # Use the configured raster cache budget (in bytes).
    cache_bytes = config.processing.raster_window_mb * 1024**2

    # Write beside the destination so a successful result can replace it atomically.
    # A failed or interrupted copy leaves any existing stitched DEM intact.
    with TemporaryDirectory(prefix="stitch_", dir=out_path.parent) as tmpdir:
        temporary_path = Path(tmpdir) / out_path.name

        # GDAL streams the virtual mosaic into a physical raster, preserving its
        # grid, CRS, elevation values and NoData metadata.
        with (
            rasterio.Env(GDAL_CACHEMAX=cache_bytes, GDAL_TIFF_INTERNAL_MASK=True),
            rasterio.open(vrt_path) as src,
        ):
            copy_raster(
                src,
                str(temporary_path),
                driver="GTiff",
                strict=True,
                TILED="YES",
                COMPRESS=config.processing.compression.upper(),
                BIGTIFF="IF_SAFER",
                NUM_THREADS=str(config.processing.workers),
            )

        temporary_path.replace(out_path)

    print(f"[Stitcher]: Stitched DEM saved to: {out_path}")
    return out_path
