"""
ts_helpers.py
~ Tile Stitcher Helpers
This file contains helper functions for tile_stitcher.py.
"""
import rasterio

from pathlib import Path
from rasterio.merge import merge
from rasterio.windows import Window

from utils.paths import TEMP_DIR, STITCHED_DIR, STITCHED_SUF


def initialise_directories(new_name: str) -> tuple[Path, Path]:
    """
    Ensure the stitched and temp directories exist, and return
    the output and temporary crop paths.
    """
    print("Stitcher [INFO]: Initialising directories...")
    STITCHED_DIR.mkdir(parents=True, exist_ok=True)
    temp_crop_dir = TEMP_DIR / f"cropping_{new_name}"
    temp_crop_dir.mkdir(parents=True, exist_ok=True)
    out_path = STITCHED_DIR / f"{new_name}{STITCHED_SUF}"
    print(f"Stitcher [INFO]: Directories initialised.")

    return out_path, temp_crop_dir


def _crop_tile(src_path: Path, dest_path: Path, padding: int):
    """
    Crop padding pixels from all sides of a single tile and save it.
    """
    with rasterio.open(src_path) as src:
        # Calculate new transform and profile
        window = Window(
            padding, # type: ignore
            padding,
            src.width - 2 * padding,
            src.height - 2 * padding,
        )
        new_transform = src.window_transform(window)

        profile = src.meta.copy()
        profile.update({
            'height': window.height,
            'width': window.width,
            'transform': new_transform,
        })

        # Read and write cropped data for each band
        with rasterio.open(dest_path, 'w', **profile) as dst:
            for band in src.indexes:
                data = src.read(band, window=window)
                dst.write(data, band)


def crop_tiles(tile_paths: list[Path], temp_dir: Path, padding: int) -> list[Path]:
    """
    Crop each tile in tile_paths by the given padding and return
    a list of the new cropped file paths.
    """
    cropped_paths: list[Path] = []
    for tile_path in tile_paths:
        dest = temp_dir / tile_path.name
        _crop_tile(tile_path, dest, padding)
        cropped_paths.append(dest)
    return cropped_paths


def merge_tiles(tile_paths: list[Path], out_path: Path):
    """
    Merge a list of GeoTIFF tile paths into a single mosaic at out_path.
    """
    sources = [rasterio.open(p) for p in tile_paths]
    mosaic, out_trans = merge(sources)

    out_meta = sources[0].meta.copy()
    out_meta.update({
        'driver': 'GTiff',
        'height': mosaic.shape[1],
        'width': mosaic.shape[2],
        'transform': out_trans,
    })

    with rasterio.open(out_path, 'w', **out_meta) as dst:
        dst.write(mosaic)

    # Close sources
    for src in sources:
        src.close()
