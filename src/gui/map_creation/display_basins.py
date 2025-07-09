import sys
import json
from pathlib import Path

import folium
from shapely.geometry import shape

from utils import paths
from .map_utils import setup_out_path, create_folium_map


def create_basins_layer(geojson_path: Path):
    """
    Creates a Folium GeoJson layer from a GeoJSON file containing basin geometries.
    """
    geojson_path = Path(geojson_path)
    if not geojson_path.exists():
        raise FileNotFoundError(f"GeoJSON not found: {geojson_path}")

    with open(geojson_path) as f:
        data = json.load(f)

    xs = [shape(feat['geometry']).centroid.y for feat in data.get('features', [])]
    ys = [shape(feat['geometry']).centroid.x for feat in data.get('features', [])]

    if not xs or not ys:
        print(f"No features found in GeoJSON: {geojson_path}.")
        return None, None

    center = [sum(xs) / len(xs), sum(ys) / len(ys)]

    layer = folium.GeoJson(
        str(geojson_path),
        name = 'Basins',
        style_function=lambda feat: {
            'fillColor': '#0077be', 'color': '#003f5c', 'weight': 1.5, 'fillOpacity': 0.4
        },
        tooltip=folium.GeoJsonTooltip(fields=['basin_id'], aliases=['Basin ID:'], localize=True)
    )
    return layer, center


def create_basins_map(geojson_path: Path, output_html: Path = None, **kwargs):
    """
    Creates and saves a standalone map with the basins layer.
    """
    layer, center = create_basins_layer(geojson_path, **kwargs)
    if not layer:
        return

    map = create_folium_map(center=center)
    layer.add_to(map)
    folium.LayerControl().add_to(map)

    suffix = f"{paths.MAP_SUF}{paths.HTML_SUF}"
    out_path = setup_out_path(geojson_path, paths.MAPS_DIR, suffix, output_html)

    map.save(out_path)
    print(f"Basin map saved to {out_path}")

    return out_path


if __name__ == '__main__':
    if (len(sys.argv) != 2):
        print("Usage: python display_basins.py <input.geojson>")
        sys.exit(1)

    geojson_file = Path(sys.argv[1])

    create_basins_map(geojson_file)
