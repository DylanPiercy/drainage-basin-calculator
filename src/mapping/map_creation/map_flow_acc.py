"""
map_flow_acc.py
Map Flow Accumulation Data to Folium Layer
This module provides functionality to create a Folium layer from a flow accumulation GeoTIFF.
"""
import folium
import numpy as np

from pathlib import Path

from .mapping_utils import load_data, image_to_data_uri


def _normalise_log_scale(data: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Applies log scaling and normalises data to a [0, 1] range.
    """
    # Find valid pixels
    valid_pixels = ~mask
    log_data = np.zeros_like(data, dtype=np.float32)
    log_data[~mask] = np.log1p(data[~mask])
    
    # Normalise to [0, 1] range
    if np.any(valid_pixels):
        vmin, vmax = np.nanmin(log_data[valid_pixels]), np.nanmax(log_data[valid_pixels])
        norm = (log_data - vmin) / (vmax - vmin) if vmax > vmin else np.zeros_like(log_data)
    else:
        norm = np.zeros_like(log_data)
    
    return np.clip(norm, 0, 1)


def _create_rgba_image(norm: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Converts a normalised array to a grayscale RGBA image.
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


def create_acc_layer(tif_path: Path, opacity: float = 0.7, name: str = 'Flow Accumulation') -> \
                    tuple[folium.raster_layers.ImageOverlay, list[list[float]] | None]: # type: ignore
    """
    Creates a Folium ImageOverlay layer from a GeoTIFF flow accumulation file.
    """
    # Check if the GeoTIFF path provided exists
    if not Path(tif_path).exists():
        raise FileNotFoundError(f"GeoTIFF file not found:\n   - {tif_path}")

    # Load data
    data, mask, bounds = load_data(tif_path)

    # If no data or bounds found, return None
    if data.size == 0 or bounds is None:
        return None, None

    # Normalize the data for visualisation
    norm = _normalise_log_scale(data, mask)

    # Convert normalised data to a displayable image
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
