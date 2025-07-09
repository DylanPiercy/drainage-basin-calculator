import sys
from pathlib import Path

import rasterio
import numpy as np
import folium
import colorsys

from utils import paths
from .map_utils import setup_out_path, image_to_data_uri, create_folium_map


def create_dir_layer(tif_path: Path):
    """
    Creates a Folium ImageOverlay layer from a GeoTIFF flow direction file.
    """
    with rasterio.open(tif_path) as src:
        angle_ma = src.read(1, masked=True)
        b = src.bounds
        bounds = [[b.bottom, b.left], [b.top, b.right]]

    data = angle_ma.data
    mask = angle_ma.mask | np.isnan(data)
    hue = (data % 360) / 360.0

    rows, cols = hue.shape
    rgba = np.zeros((rows, cols, 4), dtype=np.uint8)
    flat_hue = hue[~mask].ravel()
    rgbs = np.array([colorsys.hsv_to_rgb(h, 1.0, 1.0) for h in flat_hue])
    rgba[..., 3] = np.where(mask, 0, 255)
    rgba[..., :3][~mask] = (rgbs * 255).astype(np.uint8)
    img_uri = image_to_data_uri(rgba, mode='RGBA')

    layer = folium.raster_layers.ImageOverlay(
        image   = img_uri,
        bounds  = bounds,
        opacity = 0.7,
        name    = 'Flow Direction'
    )
    return layer, bounds


def create_dir_map(tif_path: Path):
    """
    Creates and saves a standalone map with the flow direction layer.
    """
    layer, bounds = create_dir_layer(tif_path)
    map = create_folium_map(bounds=bounds)
    layer.add_to(map)
    folium.LayerControl().add_to(map)

    suffix = f"_flow_dir{paths.MAP_SUF}{paths.HTML_SUF}"
    out_path = setup_out_path(tif_path, paths.DIR_MAPS_DIR, suffix)

    map.save(out_path)
    print(f"Flow direction map saved to {out_path}")

    return out_path


if __name__ == '__main__':
    if (len(sys.argv) != 2):
        print("Usage: python display_flow_dir.py <flow_direction.tif>")
        sys.exit(1)

    tif_file = Path(sys.argv[1])

    create_dir_map(tif_file)
