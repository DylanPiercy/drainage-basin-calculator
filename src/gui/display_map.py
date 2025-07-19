#!/usr/bin/env python3
import sys
import folium
from pathlib import Path

from utils import D8_MASTER_SUF, DINF_MASTER_SUF, MAPS_DIR
from .map_creation import create_folium_map, setup_out_path
from .map_creation import create_elevation_layer
from .map_creation import create_dir_layer
from .map_creation import create_acc_layer
from .map_creation import create_basins_layer


def _create_layer_safely(create_layer_func, *args):
    """
    Helper function to create a map layer safely, catching exceptions.
    Returns the layer and bounds if successful, or None if an error occurs.
    """
    try:
        layer, bounds_or_center = create_layer_func(*args)
        if not layer or layer is None or bounds_or_center is None:
            return None, None
        return layer, bounds_or_center
    except (ValueError, FileNotFoundError, IOError, RuntimeError) as e:
        print(f"Error: {e}")
        return None, None


def create_master_map(dem_path: Path,
                      dir_path: Path | None = None,
                      acc_path: Path | None = None,
                      basins_path: Path | None = None,
                      method: str = "dinf"
                    ):
    """
    Generates a master Folium map with elevation, direction, accumulation,
    and basin layers from the corresponding data files.
    """

    if method == "d8":
        suffix = f"{D8_MASTER_SUF}"
        print(f"\nGenerating D8 map with all data layers...")
    elif method == "dinf":
        suffix = f"{DINF_MASTER_SUF}"
        print(f"\nGenerating D-infinity map with all data layers...")
    else:
        raise ValueError(f"Unknown method '{method}'. Use 'd8' or 'dinf'.")
    
    print(f"Mapping from:\n   - {dem_path}\n   - {dir_path}\n   - {acc_path}\n   - {basins_path}")

    # Create all individual layers safely    
    elevation_layer, map_bounds = _create_layer_safely(create_elevation_layer, dem_path)
    if map_bounds is None:
        print("Error: Map creation failed - Could not determine map bounds.")
        return
    direction_layer, _ = _create_layer_safely(create_dir_layer, dir_path)
    accumulation_layer, _ = _create_layer_safely(create_acc_layer, acc_path)
    basins_layer, _ = _create_layer_safely(create_basins_layer, basins_path)

    # Create the base map
    map = create_folium_map(bounds=map_bounds)

    # Add layers to the map
    if elevation_layer:
        elevation_layer.add_to(map)
    if direction_layer:
        direction_layer.add_to(map)
    if accumulation_layer:
        accumulation_layer.add_to(map)
    if basins_layer:
        basins_layer.add_to(map)

    folium.LayerControl(collapsed=False).add_to(map)

    # Setup output path
    out_path = setup_out_path(dem_path, MAPS_DIR, suffix)

    # Save the map
    map.save(out_path)
    print(f"Wrote: {out_path}")

    return map


if __name__ == '__main__':
    """
    Main entry point for the script. Expects four command-line arguments:
    """
    # Check for correct number of command-line arguments
    if len(sys.argv) < 5 or len(sys.argv) > 6:
        print("Usage: python display_map.py <dem.tif> <direction.tif> <accumulation.tif> <basins.geojson> [method]")
        sys.exit(1)

    # Collect file paths from command-line arguments
    dem_file = Path(sys.argv[1])
    dir_file = Path(sys.argv[2])
    acc_file = Path(sys.argv[3])
    basins_file = Path(sys.argv[4])
    method = sys.argv[5] if len(sys.argv) > 5 else "dinf"

    # Generate the map
    try:
        create_master_map(dem_file, dir_file, acc_file, basins_file, method)
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)
