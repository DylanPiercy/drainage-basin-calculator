#!/usr/bin/env python3
import sys
import json
from pathlib import Path

import folium
from shapely.geometry import shape


def get_geojson_center(geojson_path):
    """
    Compute the geographic center (lat, lon) of all features in a GeoJSON file.
    """
    with open(geojson_path) as f:
        data = json.load(f)

    xs = []  # latitudes of centroids
    ys = []  # longitudes of centroids
    for feat in data.get('features', []):
        geom = shape(feat['geometry'])
        # shapely uses (x, y) = (lon, lat)
        lon, lat = geom.centroid.x, geom.centroid.y
        xs.append(lat)
        ys.append(lon)

    if not xs or not ys:
        raise ValueError(f"No valid features in {geojson_path}")

    return [sum(xs) / len(xs), sum(ys) / len(ys)]


def plot_geojson(geojson_path, output_html=None, tiles='OpenStreetMap', zoom_start=10):
    """
    Load a polygon GeoJSON and plot it on a Folium map, saving to HTML.

    Args:
        geojson_path: Path to the input GeoJSON file.
        output_html: Path to the output HTML (defaults to outputs/maps/<stem>_map.html).
        tiles: Basemap tileset name or URL.
        zoom_start: Initial zoom level.

    Returns:
        The Folium Map object.
    """
    geojson_path = Path(geojson_path)
    if not geojson_path.exists():
        raise FileNotFoundError(f"GeoJSON not found: {geojson_path}")

    # Determine output path
    if output_html:
        out_path = Path(output_html)
    else:
        project_root = Path.cwd()
        maps_dir = project_root / 'outputs' / 'maps'
        maps_dir.mkdir(parents=True, exist_ok=True)
        stem = geojson_path.stem
        out_path = maps_dir / f"{stem}_map.html"

    # Compute map center
    center = get_geojson_center(geojson_path)
    m = folium.Map(location=center, zoom_start=zoom_start, tiles=tiles)

    # Add GeoJSON layer
    folium.GeoJson(
        str(geojson_path),
        name='Layer',
        style_function=lambda feat: {
            'fillColor': '#0077be',
            'color': '#003f5c',
            'weight': 1,
            'fillOpacity': 0.4,
        },
        tooltip=folium.GeoJsonTooltip(
            fields=['basin_id'],
            aliases=['Basin ID:'],
            localize=True
        )
    ).add_to(m)

    folium.LayerControl().add_to(m)

    # Save map
    m.save(str(out_path))
    print(f"GeoJSON plotted to {out_path}")
    return m


def main():
    if len(sys.argv) < 2 or len(sys.argv) > 3:
        print("Usage: python plot_geojson.py <input.geojson> [output.html]")
        sys.exit(1)
    geojson_file = sys.argv[1]
    output_html = sys.argv[2] if len(sys.argv) == 3 else None
    plot_geojson(geojson_file, output_html)


if __name__ == '__main__':
    main()
