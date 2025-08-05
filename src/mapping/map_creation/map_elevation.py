"""
map_elevation.py
~ Map Elevation Data to Folium Layer
This module provides functionality to create a Folium layer from a elevation GeoTIFF.
"""
import folium
import numpy as np
import matplotlib.cm as cm
import matplotlib.colors as mcolors

from pathlib import Path
from branca.colormap import LinearColormap

from .mapping_utils import load_data, image_to_data_uri


def _normalise_elevation(dem: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Normalises elevation data to a [0, 1] range.
    """
    # Find valid pixels
    valid_pixels = ~mask
    dem_masked = np.where(valid_pixels, dem, np.nan)
    
    # Calculate min and max, ignoring NaNs
    min_val, max_val = np.nanmin(dem_masked), np.nanmax(dem_masked)

    # Normalise to [0, 1] range
    if max_val > min_val:
        norm = (dem_masked - min_val) / (max_val - min_val)
    else:
        norm = np.zeros_like(dem_masked)

    return norm


def _apply_colormap(norm: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Applies the 'terrain' colourmap to normalised elevation data.
    """
    # Get the terrain colourmap
    cmap = cm.get_cmap('terrain')
    rows, cols = norm.shape
    rgba = np.zeros((rows, cols, 4), dtype=np.uint8)

    # Only map valid pixels
    valid = ~mask
    rgba_vals = (cmap(norm[valid]) * 255).astype(np.uint8)
    rgba[valid] = rgba_vals

    return rgba


def create_elevation_layer(tif_path: Path, opacity: float = 0.7, name: str = 'Elevation') -> \
                            tuple[folium.raster_layers.ImageOverlay, list[list[float]] | None]: # type: ignore
    """
    Creates a Folium ImageOverlay layer from a GeoTIFF elevation file.
    """
    # Check if the GeoTIFF path provided exists
    if not Path(tif_path).exists():
        raise FileNotFoundError(f"GeoTIFF file not found:\n   - {tif_path}")

    # Load data
    data, mask, bounds = load_data(tif_path)

    # If no data or bounds found, return None
    if data.size == 0 or bounds is None:
        return None, None

    # Normalise the data
    norm = _normalise_elevation(data, mask)

    # Convert the data to a displayable image using the terrain colourmap
    rgba = _apply_colormap(norm, mask)
    img_uri = image_to_data_uri(rgba, mode='RGBA')

    # Create the map layer
    layer = folium.raster_layers.ImageOverlay( # type: ignore
        image=img_uri,
        bounds=bounds,
        opacity=opacity,
        name=name
    )

    return layer, bounds


def add_elevation_legend(map_obj: folium.Map, tif_path: Path, n_steps: int = 8):
    """
    Adds a terrain colourmap legend to a given map.
    """
    # Load data
    data, mask, _ = load_data(tif_path)

    # If no valid pixels, return
    valid = ~mask
    if not np.any(valid):
        return

    # Get the min and max values
    vmin = float(np.nanmin(data[valid]))
    vmax = float(np.nanmax(data[valid]))

    # Generate a list of hex colors from the Matplotlib 'terrain' colormap
    terrain_cmap = cm.get_cmap('terrain')
    colors = [mcolors.rgb2hex(terrain_cmap(i / (n_steps - 1))) for i in range(n_steps)]

    # Create a LinearColormap using these colors
    colormap = LinearColormap(colors=colors, vmin=vmin, vmax=vmax)
    colormap.caption = 'Elevation (m)'
    colormap.add_to(map_obj)
