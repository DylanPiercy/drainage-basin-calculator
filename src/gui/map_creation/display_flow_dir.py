import sys
from pathlib import Path

import rasterio
import numpy as np
import folium
import colorsys

from utils import paths
from .map_utils import setup_out_path, image_to_data_uri, create_folium_map

# TODO: Add full error handling and logging

def _load_direction_data(tif_path: Path):
    """
    Loads flow direction data and prepares it for colour mapping.
    """
    try:
        with rasterio.open(tif_path) as src:
            dir_ma = src.read(1, masked=True)
            b = src.bounds
            bounds = [[b.bottom, b.left], [b.top, b.right]]
    except rasterio.errors.RasterioIOError as e:
        raise IOError(f"Failed to read GeoTIFF file:\n   - {tif_path}")
    except Exception as e:
        raise RuntimeError(f"An unexpected error occurred while loading the GeoTIFF file:\n   - {tif_path}\nError: {e}")

    data = dir_ma.data
    mask = dir_ma.mask | np.isnan(data)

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
        raise ValueError("GeoTIFF path cannot be None.")
    if not Path(tif_path).exists():
        raise FileNotFoundError(f"GeoTIFF file not found:\n   - {tif_path}")

    # Load and process the raw data
    hue, mask, bounds = _load_direction_data(tif_path)

    if not hue or not bounds:
        return None, None

    # Convert the processed data to a displayable image
    rgba = _hue_to_rgba(hue, mask)
    img_uri = image_to_data_uri(rgba, mode='RGBA')

    # Create the map layer
    layer = folium.raster_layers.ImageOverlay(
        image=img_uri,
        bounds=bounds,
        opacity=opacity,
        name=name
    )

    return layer, bounds


def create_dir_map(tif_path: Path):
    """
    Creates and saves a standalone map with the flow direction layer.
    """
    # Create the layer from the GeoTIFF file
    try:
        layer, bounds = create_dir_layer(tif_path)
        if None in (layer, bounds):
            print(f"Error: Could not create map layer, missing valid data in GeoTIFF:\n   - {tif_path}.")
            return
    except (ValueError, FileNotFoundError, IOError, RuntimeError) as e:
        print(f"Error: {e}")
        return
    
    print(f"Creating flow direction map from:\n   - {tif_path}")

    # Create the Folium map and add the layer
    map = create_folium_map(bounds=bounds)
    layer.add_to(map)
    folium.LayerControl().add_to(map)

    # Set up the output path
    suffix = f"_flow_dir{paths.MAP_SUF}"
    out_path = setup_out_path(tif_path, paths.DIR_MAPS_DIR, suffix)

    # Save the map to the output path
    map.save(out_path)
    print(f"Wrote: {out_path}")


if __name__ == '__main__':
    if (len(sys.argv) != 2):
        print("Usage: python display_flow_dir.py <flow_direction.tif>")
        sys.exit(1)

    tif_file = Path(sys.argv[1])

    create_dir_map(tif_file)
