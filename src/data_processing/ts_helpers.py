"""
ts_helpers.py
~ Tile Stitcher Helpers
This module contains helper functions for tile_stitcher.py.
"""
import rasterio

from pathlib import Path
from rasterio.merge import merge

from utils.paths import STITCHED_DIR, STITCHED_SUF


def initialise_directories(new_name: str) -> Path:
    """
    Ensure the stitched and temp directories exist, and return
    the output and temporary crop paths.
    """
    print("[Stitcher]: Initialising directory and file...")

    STITCHED_DIR.mkdir(parents=True, exist_ok=True)
    out_path = STITCHED_DIR / f"{new_name}{STITCHED_SUF}"

    print("[Stitcher]: Directory and file initialised")

    return out_path


def merge_tiles(tile_paths: list[Path], out_path: Path):
    """
    Merge a list of GeoTIFF tiles into a single mosaic at out_path.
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
