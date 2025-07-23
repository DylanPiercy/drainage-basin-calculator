import rasterio
import folium
import numpy as np
import matplotlib.cm as cm
import matplotlib.colors as mcolors

from branca.colormap import LinearColormap
from pathlib import Path

from .map_utils import image_to_data_uri


def _load_elevation_data(tif_path):
    """
    Loads elevation data, nodata value, mask, and bounds from a GeoTIFF.
    """
    try:
        with rasterio.open(tif_path) as src:
            dem = src.read(1, masked=True)
            b = src.bounds
            bounds = [[b.bottom, b.left], [b.top, b.right]]
    except rasterio.errors.RasterioIOError as e: # type: ignore
        raise IOError(f"Failed to read GeoTIFF file:\n   - {tif_path}")
    except Exception as e:
        raise RuntimeError(f"An unexpected error occurred while loading the GeoTIFF file:\n   - {tif_path}\nError: {e}")
    
    # Create a mask for nodata values
    data = dem.data
    mask = dem.mask

    return data, mask, bounds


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

def _apply_terrain_colormap(norm: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Applies the 'terrain' colormap to normalized elevation data.
    """
    cmap = cm.get_cmap('terrain')
    rows, cols = norm.shape
    rgba = np.zeros((rows, cols, 4), dtype=np.uint8)

    # Only map valid pixels
    valid = ~mask
    rgba_vals = (cmap(norm[valid]) * 255).astype(np.uint8)
    rgba[valid] = rgba_vals

    return rgba


def create_elevation_layer(tif_path, opacity: float = 0.7, name: str = 'Elevation'):
    """
    Creates a Folium ImageOverlay layer from a GeoTIFF elevation file,
    using a terrain colormap.
    """
    if tif_path is None:
        raise ValueError("GeoTIFF path cannot be None.")
    if not Path(tif_path).exists():
        raise FileNotFoundError(f"GeoTIFF file not found:\n   - {tif_path}")

    data, mask, bounds = _load_elevation_data(tif_path)
    if data.size == 0 or bounds is None:
        return None, None

    # Normalize and apply terrain colormap
    norm = _normalize_elevation(data, mask)
    rgba = _apply_terrain_colormap(norm, mask)
    img_uri = image_to_data_uri(rgba, mode='RGBA')

    layer = folium.raster_layers.ImageOverlay( # type: ignore
        image=img_uri,
        bounds=bounds,
        opacity=opacity,
        name=name
    )
    return layer, bounds


def add_elevation_legend(map_obj: folium.Map, tif_path: Path, n_steps: int = 8):
    """
    Adds a terrain colormap legend to the given Folium map
    corresponding to the elevation colormap used in create_elevation_layer.
    """
    data, mask, _ = _load_elevation_data(tif_path)
    valid = ~mask
    if not np.any(valid):
        return

    vmin = float(np.nanmin(data[valid]))
    vmax = float(np.nanmax(data[valid]))

    # Generate a list of hex colors from the Matplotlib 'terrain' colormap
    terrain_cmap = cm.get_cmap('terrain')
    colors = [mcolors.rgb2hex(terrain_cmap(i / (n_steps - 1))) for i in range(n_steps)]

    # Create a LinearColormap using these colors
    colormap = LinearColormap(colors=colors, vmin=vmin, vmax=vmax)
    colormap.caption = 'Elevation (m)'
    colormap.add_to(map_obj)
