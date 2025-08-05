"""
display_map.py
Create and Display Master Map
This module provides functionality to create a master map using Folium,
including layers for elevation, direction, accumulation, and basins.
"""
import folium

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

from utils.paths import D8_MASTER_SUF, DINF_MASTER_SUF, MAPS_DIR
from .map_creation import (create_folium_map, setup_out_path,
                           create_elevation_layer, add_elevation_legend,
                           create_dir_layer,
                           create_acc_layer,
                           create_basins_layer)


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
    # Check method type
    if method == "d8":
        suffix = f"{D8_MASTER_SUF}"
        print(f"\n[Mapper]: Generating D8 map with all data layers...")
    elif method == "dinf":
        suffix = f"{DINF_MASTER_SUF}"
        print(f"\n[Mapper]: Generating D-infinity map with all data layers...")
    else:
        raise ValueError(f"[Mapper]: ERROR - Map creation failed - Unknown method '{method}'. Use 'd8' or 'dinf'.")
    
    print(f"[Mapper]: Mapping from provided files:\n   - {dem_path}\n   - {dir_path}\n   - {acc_path}\n   - {basins_path}")

    # Set tasks with their respective functions and arguments
    tasks = [
        ("elevation", create_elevation_layer,    (dem_path,)),
        ("direction", create_dir_layer,          (dir_path,)),
        ("accumulation", create_acc_layer,       (acc_path,)),
        ("basins",     create_basins_layer,      (basins_path,)),
    ]

    results: dict[str, tuple] = {}
    with ThreadPoolExecutor(max_workers=len(tasks)) as exe:
        futures = {
            exe.submit(_create_layer_safely, fn, *args): name
            for name, fn, args in tasks
            if args[0] is not None
        }
        for fut in as_completed(futures):
            name = futures[fut]
            layer, bounds = fut.result()
            results[name] = (layer, bounds)

    # Pull out elevation first to get the map bounds
    elevation_layer, map_bounds = results["elevation"]
    if map_bounds is None:
        raise ValueError("[Mapper]: ERROR - Map creation failed, could not determine map bounds.")
    direction_layer, _ = _create_layer_safely(create_dir_layer, dir_path)
    accumulation_layer, _ = _create_layer_safely(create_acc_layer, acc_path)
    if basins_path is not None:
        basins_layer, _ = _create_layer_safely(create_basins_layer, basins_path)
    else:
        basins_layer = None

    # Create the base map
    map = create_folium_map(bounds=map_bounds)

    # Add layers to the map
    if elevation_layer:
        elevation_layer.show = False
        elevation_layer.add_to(map)
        add_elevation_legend(map, dem_path)
    if direction_layer:
        direction_layer.show = False
        direction_layer.add_to(map)
    if accumulation_layer:
        accumulation_layer.add_to(map)
    if basins_layer:
        basins_layer.add_to(map)

    # Add layer control
    folium.LayerControl(collapsed=False).add_to(map)

    # Setup output path
    out_path = setup_out_path(dem_path, MAPS_DIR, suffix)

    # Save the map
    map.save(out_path)
    print(f"[Mapper]: Map created and saved to:\n   - {out_path}\n")

    return map
