import rasterio
import folium
import numpy as np

from pathlib import Path
from .map_utils import image_to_data_uri


def _load_elevation_data(tif_path):
    """
    Loads elevation data, nodata value, mask, and bounds from a GeoTIFF.
    """
    try:
        with rasterio.open(tif_path) as src:
            dem = src.read(1, masked=True)
            nodata = src.nodata
            b = src.bounds
            bounds = [[b.bottom, b.left], [b.top, b.right]]
    except rasterio.errors.RasterioIOError as e: # type: ignore
        raise IOError(f"Failed to read GeoTIFF file:\n   - {tif_path}")
    except Exception as e:
        raise RuntimeError(f"An unexpected error occurred while loading the GeoTIFF file:\n   - {tif_path}\nError: {e}")
    
    # Create a mask for nodata values
    mask = (dem.data == nodata) | dem.mask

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


def create_elevation_layer(tif_path, opacity: float = 0.7, name: str = 'Elevation'):
    """
    Creates a Folium ImageOverlay layer from a GeoTIFF elevation file.
    """
    # Check if the GeoTIFF path provided is valid
    if tif_path is None:
        raise ValueError("GeoTIFF path cannot be None.")
    if not Path(tif_path).exists():
        raise FileNotFoundError(f"GeoTIFF file not found:\n   - {tif_path}")

    # Load data and create a mask for nodata values
    data, mask, bounds = _load_elevation_data(tif_path)

    if data.size == 0 or bounds is None:
        return None, None
    
    # Normalize the elevation data
    norm = _normalize_elevation(data, mask)
    
    # Create a transparent RGBA image
    rgba = _create_rgba_elevation_image(norm, mask)
    img_uri = image_to_data_uri(rgba, mode='RGBA')
    
    # Create the map layer
    layer = folium.raster_layers.ImageOverlay( # type: ignore
        image=img_uri,
        bounds=bounds,
        opacity=opacity,
        name=name
    )

    return layer, bounds
