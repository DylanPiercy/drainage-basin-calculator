import sys
import json
import folium
from pathlib import Path
from shapely.geometry import shape

from utils import paths
from .map_utils import setup_out_path, create_folium_map


def _load_geojson_and_find_center(geojson_path):
    """
    Loads GeoJSON data from a file and calculate the center of all features.
    """
    # Convert the path to a Path object
    geojson_path = Path(geojson_path)

    # Load the GeoJSON data
    try:
        with open(geojson_path) as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise IOError(f"Failed to read GeoJSON file:\n   - {geojson_path}")
    except Exception as e:
        raise RuntimeError(f"An unexpected error occurred while loading the GeoJSON file:\n   - {geojson_path}\nError: {e}")

    # Check if the GeoJSON contains features
    features = data.get('features', [])
    if not features:
        print(f"No features found in GeoJSON: {geojson_path}.")
        return None, None

    # Calculate the centroid for each feature and find the average
    xs = [shape(feat['geometry']).centroid.y for feat in features]
    ys = [shape(feat['geometry']).centroid.x for feat in features]

    center = [sum(xs) / len(xs), sum(ys) / len(ys)]

    return data, center


def create_basins_layer(geojson_path, name: str = 'Basins'):
    """
    Creates a Folium GeoJson layer from a GeoJSON file containing basin geometries.
    """
    # Check if the GeoJSON path provided is valid
    if geojson_path is None:
        raise ValueError("GeoJSON path cannot be None.")
    if not Path(geojson_path).exists():
        raise FileNotFoundError(f"GeoJSON file not found:\n   - {geojson_path}")

    # Load the data
    geojson_data, center = _load_geojson_and_find_center(geojson_path)
    
    # If no data or center found, return None
    if not geojson_data or not center:
        return None, None

    # Create the styled map layer
    layer = folium.GeoJson(
        geojson_data,
        name=name,
        style_function=lambda feat: {
            'fillColor': '#0077be', 'color': '#003f5c', 'weight': 1.5, 'fillOpacity': 0.4
        },
        tooltip=folium.GeoJsonTooltip(fields=['basin_id'], aliases=['Basin ID:'], localize=True)
    )

    return layer, center


def create_basins_map(geojson_path, output_html: Path = None):
    """
    Creates and saves a standalone map with the basins layer.
    """
    # Load the GeoJSON and create the basins layer
    try:
        layer, center = create_basins_layer(geojson_path)
        if None in (layer, center):
            print(f"Error: Could not create map layer, missing valid features in GeoJSON:\n   - {geojson_path}.")
            return
    except (ValueError, FileNotFoundError, IOError, RuntimeError) as e:
        print(f"Error: {e}")
        return

    print(f"Creating basins map from:\n   - {geojson_path}")

    # Create the Folium map and add the layer
    map = create_folium_map(center=center)
    layer.add_to(map)
    folium.LayerControl().add_to(map)

    # Set up the output path
    suffix = f"{paths.MAP_SUF}"
    out_path = setup_out_path(geojson_path, paths.MAPS_DIR, suffix, output_html)

    # Save the map to the output path
    map.save(out_path)
    print(f"Wrote: {out_path}")


if __name__ == '__main__':
    if (len(sys.argv) != 2):
        print("Usage: python display_basins.py <input.geojson>")
        sys.exit(1)

    geojson_file = Path(sys.argv[1])

    create_basins_map(geojson_file)
