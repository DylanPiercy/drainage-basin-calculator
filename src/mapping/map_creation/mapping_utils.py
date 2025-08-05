"""
mapping_utils.py
Map Layer Creation Utilities
This module provides utility functions for creating map layers.
"""
import io
import base64
import rasterio
import folium

from pathlib import Path
from PIL import Image
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform_bounds, Resampling


def setup_out_path(in_path: Path, out_dir: Path, suffix: str) -> Path:
    """
    Create a standardized output HTML path in the given directory.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir / f"{in_path.stem}{suffix}"


def load_data(tif_path: Path, dst_crs: str = 'EPSG:3857') -> tuple:
    """
    Loads data, mask, and bounds from a GeoTIFF.
    """
    try:
        with rasterio.open(tif_path) as src:
            if src.crs.to_string() == dst_crs:
                dem = src.read(1, masked=True)
                b = src.bounds
            else:
                # Create an in‑memory warped view
                with WarpedVRT(src,
                            crs=dst_crs,
                            resampling=Resampling.bilinear) as vrt:
                    dem = vrt.read(1, masked=True)
                    b = vrt.bounds

    except rasterio.errors.RasterioIOError: #type: ignore
        raise IOError(f"Failed to read GeoTIFF file:\n   - {tif_path}")
    except Exception as e:
        raise RuntimeError(f"An unexpected error occurred while loading the GeoTIFF file:\n   - {tif_path}\nError: {e}")
    
    data = dem.data
    mask = dem.mask

    # Turn mercator‐bounds back into lat/lon for Folium
    west, south, east, north = transform_bounds(dst_crs, 'EPSG:4326',
                                               b.left, b.bottom,
                                               b.right, b.top,
                                               densify_pts=21)
    bounds = [[south, west], [north, east]]

    return data, mask, bounds


def image_to_data_uri(img_array: object, mode: str = 'RGBA') -> str:
    """
    Encode a NumPy array as a PNG Data URI.
    """
    img = Image.fromarray(img_array, mode=mode) # type: ignore
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    data = base64.b64encode(buf.getvalue()).decode('utf-8')

    return f'data:image/png;base64,{data}'


def create_folium_map(bounds: list,
                      centre: list | None = None,
                      zoom_start: int = 10) -> folium.Map:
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
    folium.TileLayer('OpenStreetMap', name='OpenStreetMap', control=True).add_to(map)

    # Add a blank map as a custom base layer
    # This uses a 1x1 blue PNG as a data URI for all tiles
    blue_tile = (
        'data:image/png;base64,'
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR4nGNgYAAAAAMAASsJTYQAAAAASUVORK5CYII='
    )
    folium.TileLayer(
        tiles=blue_tile,
        attr='Blank Map',
        name='Blank Map',
        overlay=False,
        control=True,
        show=False,
        min_zoom=0,
        max_zoom=22
    ).add_to(map)

    return map
