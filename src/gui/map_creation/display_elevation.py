import sys
from pathlib import Path

import rasterio
import numpy as np
import folium

from utils import paths
from .map_utils import setup_out_path, image_to_data_uri, create_folium_map


def create_elevation_layer(tif_path: Path):
    """
    Creates a Folium ImageOverlay layer from a GeoTIFF elevation file.
    """
    with rasterio.open(tif_path) as src:
        dem = src.read(1)
        nodata = src.nodata
        b = src.bounds
        bounds = [[b.bottom, b.left], [b.top, b.right]]

    dem_masked = np.where(dem == nodata, np.nan, dem)
    min_val, max_val = np.nanmin(dem_masked), np.nanmax(dem_masked)
    norm = (dem_masked - min_val) / (max_val - min_val) if max_val > min_val else np.zeros_like(dem_masked)

    gray = (1.0 - norm) * 255
    gray_uint8 = np.nan_to_num(gray, nan=0).astype(np.uint8)
    img_uri = image_to_data_uri(gray_uint8, mode='L')

    layer = folium.raster_layers.ImageOverlay(
        image   = img_uri,
        bounds  = bounds,
        opacity = 0.7,
        name    = 'Elevation'
    )

    return layer, bounds


def create_elevation_map(tif_path: Path):
    """
    Creates and saves a standalone map with the elevation layer.
    """
    layer, bounds = create_elevation_layer(tif_path)
    map = create_folium_map(bounds=bounds)
    layer.add_to(map)
    folium.LayerControl().add_to(map)

    suffix = f"_elevation{paths.MAP_SUF}{paths.HTML_SUF}"
    out_path = setup_out_path(tif_path, paths.ELEV_MAPS_DIR, suffix)

    map.save(out_path)
    print(f"Elevation map saved to {out_path}")

    return out_path


if __name__ == '__main__':
    if (len(sys.argv) != 2):
        print("Usage: python display_elevation.py <dem.tif>")
        sys.exit(1)

    dem_file = Path(sys.argv[1])

    create_elevation_map(dem_file)
