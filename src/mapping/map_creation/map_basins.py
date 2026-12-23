"""
map_basins.py
~ Map Basin Polygons to Folium Layer
This module provides functionality to create a Folium layer from a basins GeoJSON.
"""

import colorsys
import json
from pathlib import Path

import folium
import numpy as np
from shapely.geometry import shape
from shapely.strtree import STRtree


def _load_geojson_data(geojson_path: Path) -> tuple[dict | None, list[float] | None]:
    """
    Loads GeoJSON data from a file and calculate the center of all features.
    """
    # Convert the path to a Path object
    geojson_path = Path(geojson_path)

    # Load the GeoJSON data
    try:
        with open(geojson_path) as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        raise OSError(f"Failed to read GeoJSON file:\n   - {geojson_path}") from exc
    except Exception as exc:
        raise RuntimeError(
            f"An unexpected error occurred while loading the GeoJSON file:\n   - {geojson_path}\nError: {exc}"
        ) from exc

    # Check if the GeoJSON contains features
    features = data.get("features", [])
    if not features:
        print(f"No features found in GeoJSON: {geojson_path}.")
        return None, None

    # Compute centre from feature centroids
    xs, ys = [], []
    for feat in features:
        cent = shape(feat["geometry"]).centroid
        xs.append(cent.y)
        ys.append(cent.x)
    center = [sum(xs) / len(xs), sum(ys) / len(ys)]

    return data, center


def _build_neighbours(features: list, num_basins: int) -> dict[int, set[int]]:
    """
    Builds adjacency mapping between geometries where they touch.
    """
    # Build spatial index for neighbours
    geoms = [shape(feat["geometry"]) for feat in features]
    tree = STRtree(geoms)

    # Map WKB(Well-Known Binary) to index for reliable lookup
    wkb_map = {geom.wkb: idx for idx, geom in enumerate(geoms)}
    neighbours = {i: set() for i in range(num_basins)}

    for i, geom in enumerate(geoms):
        for other in tree.query(geom):
            j = int(other) if isinstance(other, (int, np.integer)) else wkb_map.get(other.wkb)
            if j is None:
                continue
            if i != j and geom.touches(geoms[j]):
                neighbours[i].add(j)

    return neighbours


def _assign_hues(neighbours: dict[int, set[int]], num_basins: int) -> list[float | None]:
    """
    Assigns hues to each feature to maximise contrast with neighbours.
    """
    # Greedy hue assignment from a fixed candidate set
    num_hues = min(max(10, num_basins), 100)
    candidate_hues = [float(h) for h in np.linspace(0, 1, num_hues, endpoint=False)]

    # Order basins by degree (high first)
    order = sorted(range(num_basins), key=lambda i: len(neighbours[i]), reverse=True)
    hues: list[float | None] = [None] * num_basins
    for i in order:
        used = [h for j, h in enumerate(hues) if j in neighbours[i] and h is not None]
        if not used:
            hues[i] = candidate_hues[0]
        else:
            best, best_dist = None, -1
            for h in candidate_hues:
                d = min(min(abs(h - u), 1 - abs(h - u)) for u in used)
                if d > best_dist:
                    best_dist, best = d, h
            hues[i] = best

    return hues


def _convert_hues_to_hex(hues: list[float | None]) -> list[str]:
    """
    Converts HSV hues (saturation=1, value=1) to hex colour codes.
    """
    colour_list = []
    for h in hues:
        if h is None:
            raise ValueError("Hue assignment failed for a basin")
        r, g, b = colorsys.hsv_to_rgb(h, 1.0, 1.0)
        colour_list.append(f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}")

    return colour_list


def create_basins_layer(geojson_path: Path, name: str = "Basins"):
    """
    Creates a Folium GeoJson layer where each basin is given a distinct colour.
    Uses a greedy adjacency-based hue assignment to maximise contrast between neighbours.
    """
    # Check if the GeoJSON path provided exists
    if not Path(geojson_path).exists():
        raise FileNotFoundError(f"GeoJSON file not found:\n   - {geojson_path}")

    # Load data
    geojson_data, center = _load_geojson_data(geojson_path)
    if not geojson_data:
        return None, None

    # Get features
    features = geojson_data["features"]
    num_basins = len(features)

    # Build neighbours
    neighbours = _build_neighbours(features, num_basins)

    # Assign hues
    hues = _assign_hues(neighbours, num_basins)

    # Convert hues to hex colours
    colour_list = _convert_hues_to_hex(hues)

    # Assign colour property
    for feat, color in zip(features, colour_list, strict=True):
        feat.setdefault("properties", {})["_color"] = color

    # Create the basins layer
    layer = folium.GeoJson(
        geojson_data,
        name=name,
        style_function=lambda feat: {
            "fillColor": feat["properties"]["_color"],
            "color": feat["properties"]["_color"],
            "weight": 1,
            "fillOpacity": 0.6,
        },
        # Add tooltips for each basin
        tooltip=folium.GeoJsonTooltip(
            fields=["basin_id", "outlet_accum", "basin_area"],
            aliases=["Basin ID:", "Outlet Accumulation:", "Basin Area (Km²):"],
            localize=True,
        ),
    )

    return layer, center
