"""
map_flow_dir.py
Map Flow Direction Data to Folium Layer
This module provides functionality to create a Folium layer from a flow direction GeoTIFF.
"""

import colorsys
from pathlib import Path

import numpy as np
from folium.raster_layers import ImageOverlay
from rasterio.warp import Resampling

from .mapping_utils import image_to_data_uri, load_data


def _hue_to_rgba(hue: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Converts a hue array to a full-color RGBA image array.
    """
    # Apply color where the mask is false
    valid_pixels = ~mask
    flat_hue = hue[valid_pixels].ravel()

    # Replace NaNs in flat_hue with 0.0
    flat_hue = np.nan_to_num(flat_hue, nan=0.0)

    # Vectorized conversion from HSV (hue, saturation, value) to RGB
    rgbs = np.array([colorsys.hsv_to_rgb(h, 1.0, 1.0) for h in flat_hue]).reshape(-1, 3)

    # Assign RGB and Alpha channels
    rows, cols = hue.shape
    rgba = np.zeros((rows, cols, 4), dtype=np.uint8)
    rgba[..., :3][valid_pixels] = (rgbs * 255).astype(np.uint8)
    rgba[..., 3] = np.where(mask, 0, 255)  # Transparent where masked

    return rgba


def create_dir_layer(
    tif_path: Path,
    opacity: float = 0.7,
    name: str = "Flow Direction",
    *,
    max_dimension: int | None = None,
) -> tuple[ImageOverlay | None, list[list[float]] | None]:
    """
    Creates a Folium ImageOverlay layer from a GeoTIFF flow direction file.
    """
    # Check if the GeoTIFF path provided exists
    if not Path(tif_path).exists():
        raise FileNotFoundError(f"GeoTIFF file not found:\n   - {tif_path}")

    # Load data
    # Nearest-neighbour sampling preserves circular angles and NaN self-receivers.
    data, mask, bounds = load_data(tif_path, max_dimension=max_dimension, resampling=Resampling.nearest)

    # If no data or bounds found, return None
    if data.size == 0 or bounds is None:
        return None, None

    # Convert angles (0-360) to hue values (0-1)
    hue = (data % 360) / 360.0

    # Convert the data to a displayable image
    rgba = _hue_to_rgba(hue, mask)
    img_uri = image_to_data_uri(rgba, mode="RGBA")

    # Create the map layer
    layer = ImageOverlay(image=img_uri, bounds=bounds, opacity=opacity, name=name)

    return layer, bounds
