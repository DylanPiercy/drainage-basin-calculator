"""
mapping_utils.py
Map Layer Creation Utilities
This module provides utility functions for creating map layers.
"""

import base64
import io
from contextlib import nullcontext
from pathlib import Path

import folium
import numpy as np
import rasterio
from PIL import Image
from rasterio.errors import RasterioIOError
from rasterio.vrt import WarpedVRT
from rasterio.warp import Resampling, transform_bounds


def setup_out_path(in_path: Path, out_dir: Path, suffix: str) -> Path:
    """
    Create a standardized output HTML path in the given directory.
    """
    return out_dir / f"{in_path.stem}{suffix}"


def load_data(
    tif_path: Path,
    dst_crs: str = "EPSG:3857",
    *,
    max_dimension: int | None = None,
    resampling: Resampling = Resampling.bilinear,
) -> tuple:
    """
    Loads data, mask, and bounds from a GeoTIFF.
    """
    try:
        with (
            rasterio.open(tif_path) as src,
            nullcontext(src)
            if src.crs.to_string() == dst_crs
            else WarpedVRT(src, crs=dst_crs, resampling=resampling) as vrt,
        ):
            height, width = vrt.height, vrt.width

            # Reduce the preview dimensions while retaining the full raster bounds.
            if max_dimension is not None and max(height, width) > max_dimension:
                scale = max_dimension / max(height, width)
                height = max(1, round(height * scale))
                width = max(1, round(width * scale))

            dem = vrt.read(1, out_shape=(height, width), masked=True, resampling=resampling)
            b = vrt.bounds

    except RasterioIOError as exc:
        raise OSError(f"Failed to read GeoTIFF file:\n   - {tif_path}") from exc
    except Exception as exc:
        raise RuntimeError(
            f"An unexpected error occurred while loading the GeoTIFF file:\n   - {tif_path}\nError: {exc}"
        ) from exc

    data = dem.data
    mask = np.ma.getmaskarray(dem)  # Always return a full-size Boolean mask.

    # Turn mercator‐bounds back into lat/lon for Folium
    west, south, east, north = transform_bounds(dst_crs, "EPSG:4326", b.left, b.bottom, b.right, b.top, densify_pts=21)
    bounds = [[south, west], [north, east]]

    return data, mask, bounds


def image_to_data_uri(img_array: object, mode: str = "RGBA") -> str:
    """
    Encode a NumPy array as a PNG Data URI.
    """
    img = Image.fromarray(img_array, mode=mode)  # type: ignore
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    data = base64.b64encode(buf.getvalue()).decode("utf-8")

    return f"data:image/png;base64,{data}"


def create_folium_map(bounds: list, centre: list | None = None, zoom_start: int = 10) -> folium.Map:
    """
    Create a Folium map centered on the provided bounds or center point.
    """
    map_centre = centre

    # Calculate center from bounds: [[south, west], [north, east]]
    if map_centre is None:
        south, west = bounds[0]
        north, east = bounds[1]
        map_centre = [(south + north) / 2.0, (west + east) / 2.0]

    # Create the map with no default base tiles
    map = folium.Map(location=map_centre, zoom_start=zoom_start, tiles=None)

    # Add OpenStreetMap as a base layer
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap", control=True).add_to(map)

    # Add a blank map as a custom base layer
    # This uses a 1x1 blue PNG as a data URI for all tiles
    blue_tile = (
        "data:image/png;base64,"
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR4nGNgYAAAAAMAASsJTYQAAAAASUVORK5CYII="
    )
    folium.TileLayer(
        tiles=blue_tile,
        attr="Blank Map",
        name="Blank Map",
        overlay=False,
        control=True,
        show=False,
        min_zoom=0,
        max_zoom=22,
    ).add_to(map)

    return map
