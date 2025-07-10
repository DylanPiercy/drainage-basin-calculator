import sys
from pathlib import Path

import rasterio
import numpy as np
import folium

from utils import paths
from .map_utils import setup_out_path, image_to_data_uri, create_folium_map

# TODO: Add full error handling and logging

def _load_accumulation_data(tif_path: Path):
    """
    Loads flow accumulation data, mask, and bounds from a GeoTIFF.
    """
    with rasterio.open(tif_path) as src:
        acc_ma = src.read(1, masked=True)
        b = src.bounds
        bounds = [[b.bottom, b.left], [b.top, b.right]]

    data = acc_ma.data
    mask = acc_ma.mask | (data <= 0)

    return data, mask, bounds


def _normalize_log_scale(data: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Applies log scaling and normalizes data to a [0, 1] range.
    """
    log_data = np.log1p(data) # Use log1p to handle values of 0
    valid_pixels = ~mask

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


def create_acc_layer(tif_path: Path, opacity: float = 0.7, name: str = 'Flow Accumulation'):
    """
    Creates a Folium ImageOverlay layer from a GeoTIFF flow accumulation file.
    """
    # Load the raw data
    data, mask, bounds = _load_accumulation_data(tif_path)

    # Normalize the data for visualization
    norm = _normalize_log_scale(data, mask)

    # Convert normalized data to a displayable image
    rgba = _create_rgba_image(norm, mask)
    img_uri = image_to_data_uri(rgba, mode='RGBA')

    # Create the final map layer
    layer = folium.raster_layers.ImageOverlay(
        image=img_uri,
        bounds=bounds,
        opacity=opacity,
        name=name
    )

    return layer, bounds


def create_acc_map(tif_path: Path):
    """
    Creates and saves a standalone map with the flow accumulation layer.
    """
    # Create the layer from the GeoTIFF file
    layer, bounds = create_acc_layer(tif_path)

    # Create the Folium map and add the layer
    map = create_folium_map(bounds=bounds)
    layer.add_to(map)
    folium.LayerControl().add_to(map)

    # Set up the output path
    suffix = f"_flow_acc{paths.MAP_SUF}{paths.HTML_SUF}"
    out_path = setup_out_path(tif_path, paths.ACC_MAPS_DIR, suffix)

    # Save the map to the output path
    map.save(out_path)
    print(f"Flow accumulation map saved to {out_path}")

    return out_path


if __name__ == '__main__':
    if (len(sys.argv) != 2):
        print("Usage: python display_flow_acc.py <flow_accumulation.tif>")
        sys.exit(1)

    tif_file = Path(sys.argv[1])

    create_acc_map(tif_file)