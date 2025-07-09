import sys
from pathlib import Path

import rasterio
import numpy as np
import folium

from utils import paths
from .map_utils import setup_out_path, image_to_data_uri, create_folium_map


def create_acc_layer(tif_path: Path):
    """
    Creates a Folium ImageOverlay layer from a GeoTIFF flow accumulation file.
    """
    with rasterio.open(tif_path) as src:
        acc_ma = src.read(1, masked=True)
        b = src.bounds
        bounds = [[b.bottom, b.left], [b.top, b.right]]

    data = acc_ma.data
    mask = acc_ma.mask | (data <= 0)
    log_data = np.log1p(data)
    valid = ~mask

    if np.any(valid):
        vmin, vmax = np.nanmin(log_data[valid]), np.nanmax(log_data[valid])
        norm = (log_data - vmin) / (vmax - vmin) if vmax > vmin else np.zeros_like(log_data)
    else:
        norm = np.zeros_like(log_data)

    norm = np.clip(norm, 0, 1)
    gray = (1.0 - norm) * 255
    gray_uint8 = np.nan_to_num(gray, nan=0).astype(np.uint8)

    rows, cols = gray_uint8.shape
    rgba = np.zeros((rows, cols, 4), dtype=np.uint8)
    rgba[..., :3] = gray_uint8[..., None]
    rgba[..., 3] = np.where(mask, 0, 255)
    img_uri = image_to_data_uri(rgba, mode='RGBA')

    layer = folium.raster_layers.ImageOverlay(
        image   = img_uri,
        bounds  = bounds,
        opacity = 0.7,
        name    = 'Flow Accumulation'
    )
    return layer, bounds


def create_acc_map(tif_path: Path):
    """
    Creates and saves a standalone map with the flow accumulation layer.
    """
    layer, bounds = create_acc_layer(tif_path)
    map = create_folium_map(bounds=bounds)
    layer.add_to(map)
    folium.LayerControl().add_to(map)

    suffix = f"_flow_acc{paths.MAP_SUF}{paths.HTML_SUF}"
    out_path = setup_out_path(tif_path, paths.ACC_MAPS_DIR, suffix)

    map.save(out_path)
    print(f"Flow accumulation map saved to {out_path}")

    return out_path


if __name__ == '__main__':
    if (len(sys.argv) != 2):
        print("Usage: python display_flow_acc.py <flow_accumulation.tif>")
        sys.exit(1)

    tif_file = Path(sys.argv[1])

    create_acc_map(tif_file)