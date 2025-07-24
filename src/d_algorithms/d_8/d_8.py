import rasterio

from pathlib import Path

from .flow_dir_d8 import calc_flow_direction
from .flow_acc_d8 import calc_flow_accumulation
from d_algorithms.d_utils import setup_output_dirs, read_dem, write_tiff


def compute_d8(in_dem: Path) -> tuple[Path, Path]: 
    """
    Main function to compute D8 flow direction and accumulation
    and save the results as GeoTIFFs.
    """
    tile_name = in_dem.name
    print(f"\n[D8]: Starting D8 flow algorithm for tile -> {tile_name}")

    # Setup output directories
    dir_tif, acc_tif = setup_output_dirs(in_dem.stem, "d8")

    # Read the input DEM
    dem, nodata, transform, profile, mask = read_dem(in_dem)
    cellsize_x = transform.a
    cellsize_y = -transform.e

    # Compute D8 flow direction and accumulation
    print(f"[D8]: Computing D8 flow direction for tile -> {tile_name}")
    angles, r_rows, r_cols = calc_flow_direction(dem, nodata, cellsize_x, cellsize_y)
    print(f"[D8]: D8 flow direction calculated for tile -> {tile_name}")
        
    print(f"[D8]: Computing D8 flow accumulation for tile -> {tile_name}")
    acc = calc_flow_accumulation(dem, mask, nodata, r_rows, r_cols)
    print(f"[D8]: D8 flow accumulation calculated for tile -> {tile_name}")

    # Write the results to GeoTIFFs
    print(f"[D8]: Writing D8 output GeoTIFFs for tile -> {tile_name}")
    write_tiff(dir_tif, angles, profile, rasterio.float32, nodata)
    write_tiff(acc_tif, acc, profile, rasterio.float64, nodata)

    print(f"[D8]: D8 flow algorithm completed for tile -> {tile_name}\n")

    return dir_tif, acc_tif
