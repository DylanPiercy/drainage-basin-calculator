#!/usr/bin/env python3
import sys
from pathlib import Path
import folium

# Custom modules
from utils import paths
from .map_creation import create_folium_map, setup_out_path
from .map_creation import create_elevation_layer
from .map_creation import create_dir_layer
from .map_creation import create_acc_layer
from .map_creation import create_basins_layer

def create_master_map(dem_path: Path,
                      dir_path: Path,
                      acc_path: Path,
                      basins_path: Path
                    ):
    """
    Generates a master Folium map with elevation, direction, accumulation,
    and basin layers from the corresponding data files.
    """
    print("\nGenerating map with all data layers...")

    # --- Create all individual layers ---
    # The bounds from the elevation layer will be used to center the map.
    elevation_layer, map_bounds = create_elevation_layer(dem_path)
    direction_layer, _ = create_dir_layer(dir_path)
    accumulation_layer, _ = create_acc_layer(acc_path)
    basins_layer, _ = create_basins_layer(basins_path)

    # --- Create the base map ---
    map = create_folium_map(bounds=map_bounds)

    # --- Add layers to the map ---
    # Add raster layers first to ensure they are underneath the vector layer.
    elevation_layer.add_to(map)
    direction_layer.add_to(map)
    accumulation_layer.add_to(map)
    if basins_layer:
        basins_layer.add_to(map)

    # --- Finalize and save the map ---
    folium.LayerControl(collapsed=False).add_to(map)

    suffix = f"_master{paths.MAP_SUF}{paths.HTML_SUF}"
    # Use the DEM's name as the base for the output file
    out_path = setup_out_path(dem_path, paths.MAPS_DIR, suffix)

    map.save(out_path)
    print(f"Map saved to {out_path}")

    return map

if __name__ == '__main__':
    if len(sys.argv) != 5:
        print("Usage: python display_map.py <dem.tif> <direction.tif> <accumulation.tif> <basins.geojson>")
        sys.exit(1)

    # Collect file paths from command-line arguments
    dem_file = Path(sys.argv[1])
    dir_file = Path(sys.argv[2])
    acc_file = Path(sys.argv[3])
    basins_file = Path(sys.argv[4])

    # Generate the map
    create_master_map(dem_file, dir_file, acc_file, basins_file)
