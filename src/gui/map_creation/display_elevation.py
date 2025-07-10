import sys
from pathlib import Path

import rasterio
import numpy as np
import folium

from utils import paths
from .map_utils import setup_out_path, image_to_data_uri, create_folium_map

# TODO: Add full error handling and logging

def _load_elevation_data(tif_path: Path):
    """
    Loads elevation data, nodata value, mask, and bounds from a GeoTIFF.
    """
    with rasterio.open(tif_path) as src:
        dem = src.read(1, masked=True)
        nodata = src.nodata
        b = src.bounds
        bounds = [[b.bottom, b.left], [b.top, b.right]]
    
    # Create a mask for nodata values
    mask = (dem.data == nodata) | (dem.data <= 0) | dem.mask

    return dem.data, mask, bounds


def _normalize_elevation(dem: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Normalizes elevation data to a [0, 1] range.
    """
    # Find valid pixels
    valid_pixels = ~mask
    dem_masked = np.where(valid_pixels, dem, np.nan)
    
    # Calculate min and max, ignoring NaNs
    min_val, max_val = np.nanmin(dem_masked), np.nanmax(dem_masked)

    # Normalize to [0, 1] range
    if max_val > min_val:
        norm = (dem_masked - min_val) / (max_val - min_val)
    else:
        norm = np.zeros_like(dem_masked)

    return norm


def _create_rgba_elevation_image(norm: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Converts a normalized array to a grayscale RGBA image with transparency.
    """
    # Invert so higher elevations are darker
    gray = (1.0 - norm) * 255
    gray_uint8 = np.nan_to_num(gray, nan=0).astype(np.uint8)

    # Create an RGBA image
    rows, cols = gray_uint8.shape
    rgba = np.zeros((rows, cols, 4), dtype=np.uint8)
    rgba[..., :3] = gray_uint8[..., None]
    rgba[..., 3] = np.where(mask, 0, 255) # Transparent where masked

    return rgba


def create_elevation_layer(tif_path: Path, opacity: float = 0.7, name: str = 'Elevation'):
    """
    Creates a Folium ImageOverlay layer from a GeoTIFF elevation file.
    """
    # Load data and create a mask for nodata values
    dem, mask, bounds = _load_elevation_data(tif_path)
    
    # Normalize the elevation data
    norm = _normalize_elevation(dem, mask)
    
    # Create a transparent RGBA image
    rgba = _create_rgba_elevation_image(norm, mask)
    img_uri = image_to_data_uri(rgba, mode='RGBA')
    
    # Create the map layer
    layer = folium.raster_layers.ImageOverlay(
        image=img_uri,
        bounds=bounds,
        opacity=opacity,
        name=name
    )

    return layer, bounds


def create_elevation_map(tif_path: Path):
    """
    Creates and saves a standalone map with the elevation layer.
    """
    # Create the layer from the GeoTIFF file
    layer, bounds = create_elevation_layer(tif_path)

    # Create the Folium map and add the layer
    map = create_folium_map(bounds=bounds)
    layer.add_to(map)
    folium.LayerControl().add_to(map)

    # Set up the output path
    suffix = f"_elevation{paths.MAP_SUF}"
    out_path = setup_out_path(tif_path, paths.ELEV_MAPS_DIR, suffix)

    # Save the map to the output path
    map.save(out_path)
    print(f"Elevation map saved to {out_path}")

    return out_path


if __name__ == '__main__':
    if (len(sys.argv) != 2):
        print("Usage: python display_elevation.py <dem.tif>")
        sys.exit(1)

    dem_file = Path(sys.argv[1])

    create_elevation_map(dem_file)
