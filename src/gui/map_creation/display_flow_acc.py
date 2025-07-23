import rasterio
import folium
import numpy as np

from pathlib import Path
from .map_utils import image_to_data_uri


def _load_accumulation_data(tif_path):
    """
    Loads flow accumulation data, mask, and bounds from a GeoTIFF.
    """
    try:
        with rasterio.open(tif_path) as src:
            acc_ma = src.read(1, masked=True)
            b = src.bounds
            bounds = [[b.bottom, b.left], [b.top, b.right]]
    except rasterio.errors.RasterioIOError as e: # type: ignore
        raise IOError(f"Failed to read GeoTIFF file:\n   - {tif_path}")
    except Exception as e:
        raise RuntimeError(f"An unexpected error occurred while loading the GeoTIFF file:\n   - {tif_path}\nError: {e}")


    data = acc_ma.data
    mask = acc_ma.mask

    return data, mask, bounds


def _normalize_log_scale(data: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Applies log scaling and normalizes data to a [0, 1] range.
    """
    valid_pixels = ~mask
    log_data = np.zeros_like(data, dtype=np.float32)
    log_data[~mask] = np.log1p(data[~mask])
    
    if np.any(valid_pixels):
        vmin, vmax = np.nanmin(log_data[valid_pixels]), np.nanmax(log_data[valid_pixels])
        norm = (log_data - vmin) / (vmax - vmin) if vmax > vmin else np.zeros_like(log_data)
    else:
        norm = np.zeros_like(log_data)
    
    return np.clip(norm, 0, 1)


def _create_rgba_image(norm: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Converts a normalized array to a grayscale RGBA image.
    """
    # Invert so higher values are darker
    gray = (1.0 - norm) * 255
    gray_uint8 = np.nan_to_num(gray, nan=0).astype(np.uint8)

    # Create an RGBA image
    rows, cols = gray_uint8.shape
    rgba = np.zeros((rows, cols, 4), dtype=np.uint8)
    rgba[..., :3] = gray_uint8[..., None]
    rgba[..., 3] = np.where(mask, 0, 255) # Transparent where masked

    return rgba


def create_acc_layer(tif_path, opacity: float = 0.7, name: str = 'Flow Accumulation'):
    """
    Creates a Folium ImageOverlay layer from a GeoTIFF flow accumulation file.
    """
    # Check if the GeoTIFF path provided is valid
    if tif_path is None:
        raise ValueError("GeoTIFF path cannot be None.")
    if not Path(tif_path).exists():
        raise FileNotFoundError(f"GeoTIFF file not found:\n   - {tif_path}")

    # Load the data
    data, mask, bounds = _load_accumulation_data(tif_path)

    # If no data or bounds found, return None
    if data.size == 0 or bounds is None:
        return None, None

    # Normalize the data for visualization
    norm = _normalize_log_scale(data, mask)

    # Convert normalized data to a displayable image
    rgba = _create_rgba_image(norm, mask)
    img_uri = image_to_data_uri(rgba, mode='RGBA')

    # Create the final map layer
    layer = folium.raster_layers.ImageOverlay( # type: ignore
        image=img_uri,
        bounds=bounds,
        opacity=opacity,
        name=name
    )

    return layer, bounds
