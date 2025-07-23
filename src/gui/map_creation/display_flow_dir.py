import rasterio
import folium
import colorsys
import numpy as np

from pathlib import Path
from .map_utils import image_to_data_uri


def _load_direction_data(tif_path: Path):
    """
    Loads flow direction data and prepares it for colour mapping.
    """
    try:
        with rasterio.open(tif_path) as src:
            dir_ma = src.read(1, masked=True)
            b = src.bounds
            nodata = src.nodata
            bounds = [[b.bottom, b.left], [b.top, b.right]]
    except rasterio.errors.RasterioIOError as e: # type: ignore
        raise IOError(f"Failed to read GeoTIFF file:\n   - {tif_path}")
    except Exception as e:
        raise RuntimeError(f"An unexpected error occurred while loading the GeoTIFF file:\n   - {tif_path}\nError: {e}")

    data = dir_ma.data
    mask = dir_ma.mask

    # Convert angles (0-360) to hue values (0-1)
    hue = (data % 360) / 360.0

    return hue, mask, bounds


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
    rgbs = np.array([colorsys.hsv_to_rgb(h, 1.0, 1.0) for h in flat_hue])

    # Assign RGB and Alpha channels
    rows, cols = hue.shape
    rgba = np.zeros((rows, cols, 4), dtype=np.uint8)
    rgba[..., :3][valid_pixels] = (rgbs * 255).astype(np.uint8)
    rgba[..., 3] = np.where(mask, 0, 255) # Transparent where masked

    return rgba


def create_dir_layer(tif_path: Path, opacity=0.7, name='Flow Direction'):
    """
    Creates a Folium ImageOverlay layer from a GeoTIFF flow direction file.
    """
    # Check if the GeoTIFF path provided is valid
    if tif_path is None:
        raise ValueError("GeoTIFF path is None.")
    if not Path(tif_path).exists():
        raise FileNotFoundError(f"GeoTIFF file not found:\n   - {tif_path}")

    # Load and process the raw data
    hue, mask, bounds = _load_direction_data(tif_path)

    if hue.size == 0 or bounds is None:
        return None, None

    # Convert the processed data to a displayable image
    rgba = _hue_to_rgba(hue, mask)
    img_uri = image_to_data_uri(rgba, mode='RGBA')

    # Create the map layer
    layer = folium.raster_layers.ImageOverlay( # type: ignore
        image=img_uri,
        bounds=bounds,
        opacity=opacity,
        name=name
    )

    return layer, bounds
