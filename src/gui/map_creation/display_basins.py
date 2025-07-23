import json
import folium
import numpy as np
import colorsys

from pathlib import Path
from shapely.geometry import shape
from shapely.strtree import STRtree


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
    except json.JSONDecodeError:
        raise IOError(f"Failed to read GeoJSON file:\n   - {geojson_path}")
    except Exception as e:
        raise RuntimeError(f"An unexpected error occurred while loading the GeoJSON file:\n   - {geojson_path}\nError: {e}")

    # Check if the GeoJSON contains features
    features = data.get('features', [])
    if not features:
        print(f"No features found in GeoJSON: {geojson_path}.")
        return None, None

    # Compute center from feature centroids
    xs, ys = [], []
    for feat in features:
        cent = shape(feat['geometry']).centroid
        xs.append(cent.y)
        ys.append(cent.x)
    center = [sum(xs) / len(xs), sum(ys) / len(ys)]
    return data, center


def create_basins_layer(geojson_path, name: str = 'Basins'):
    """
    Creates a Folium GeoJson layer where each basin is given a distinct color.
    Uses a greedy adjacency-based hue assignment to maximize contrast between neighbors.
    """
    # Check if the GeoJSON path provided is valid
    if geojson_path is None:
        raise ValueError("GeoJSON path cannot be None.")
    if not Path(geojson_path).exists():
        raise FileNotFoundError(f"GeoJSON file not found:\n   - {geojson_path}")

    # Load the data
    geojson_data, center = _load_geojson_and_find_center(geojson_path)
    if not geojson_data:
        return None, None

    features = geojson_data['features']
    N = len(features)

        # Build spatial index for adjacency
    geoms = [shape(feat['geometry']) for feat in features]
    tree = STRtree(geoms)

    # Map WKB to index for reliable lookup
    wkb_map = {geom.wkb: idx for idx, geom in enumerate(geoms)}
    neighbors = {i: set() for i in range(N)}
    for i, geom in enumerate(geoms):
        for other in tree.query(geom):
            # STRtree may return integer indices or geometry objects
            if isinstance(other, (int, np.integer)):
                j = int(other)
            else:
                j = wkb_map.get(other.wkb)
            if j is None:
                continue
            if i != j and geom.touches(geoms[j]):
                neighbors[i].add(j)

    # Greedy hue assignment from a fixed candidate set
    M = min(max(10, N), 100)
    candidate_hues = np.linspace(0, 1, M, endpoint=False)
    # Order basins by degree (high first)
    order = sorted(range(N), key=lambda i: len(neighbors[i]), reverse=True)
    hues = [None] * N
    for i in order:
        used = [h for j, h in enumerate(hues) if j in neighbors[i] and h is not None]
        if not used:
            hues[i] = candidate_hues[0]
        else:
            best, best_dist = None, -1
            for h in candidate_hues:
                d = min(min(abs(h - u), 1 - abs(h - u)) for u in used)
                if d > best_dist:
                    best_dist, best = d, h
            hues[i] = best

    # Convert hues to hex colors
    color_list = []
    for h in hues:
        if h is None:
            raise ValueError("Hue assignment failed for a basin")
        r, g, b = colorsys.hsv_to_rgb(h, 1.0, 1.0)
        color_list.append('#{:02x}{:02x}{:02x}'.format(int(r*255), int(g*255), int(b*255)))

    # Assign color property
    for feat, color in zip(features, color_list):
        feat.setdefault('properties', {})['_color'] = color

    # Create styled GeoJson layer
    layer = folium.GeoJson(
        geojson_data,
        name=name,
        style_function=lambda feat: {
            'fillColor': feat['properties']['_color'],
            'color': feat['properties']['_color'],
            'weight': 1,
            'fillOpacity': 0.6
        },
        tooltip=folium.GeoJsonTooltip(
            fields=['basin_id', 'outlet_accum', 'basin_area'],
            aliases=['Basin ID:', 'Outlet Accumulation:', 'Basin Area (Km²):'],
            localize=True
        )
    )

    return layer, center
