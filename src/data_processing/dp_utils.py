import rasterio
import numpy as np

from pathlib import Path
from rasterio.windows import Window
from rasterio.transform import from_origin

from utils import read_dem, nbr_offsets


def read_padded_dem(tile_path: Path, padding: int):
    """
    Loads a DEM tile and pads it by pulling strips from its 8 neighbors.
    If a neighbor does not exist, it pads with zeros.
    """
    from src.data_processing.tile_finder import find_next_tile
    print(f"Padding: Reading original DEM -> {tile_path.name}")
    dem, nodata, transform, profile = read_dem(tile_path)
    nrows, ncols = dem.shape

    padded_shape = (nrows + 2 * padding, ncols + 2 * padding)
    padded_dem = np.full(padded_shape, 0, dtype=dem.dtype)  # Pad with 0 for missing neighbors
    padded_dem[padding:-padding, padding:-padding] = dem

    print(f"Padding: Finding and reading {padding}-pixel strips from 8 neighbors...")
    for drow, dcol in nbr_offsets:
        neighbor_path = find_next_tile(tile_path, (drow, dcol))

        if not (neighbor_path and neighbor_path.exists()):
            print(f"Padding: No neighbor found for offset ({drow}, {dcol}). Using zeros.")
            continue

        with rasterio.open(neighbor_path) as n_src:
            # Define source window in neighbor based on relative position
            if drow == -1: src_r_slice = slice(n_src.height - padding, n_src.height)  # Top edge of neighbor
            elif drow == 1: src_r_slice = slice(0, padding)  # Bottom edge of neighbor
            else: src_r_slice = slice(0, n_src.height)  # Full height

            if dcol == -1: src_c_slice = slice(n_src.width - padding, n_src.width)  # Left edge of neighbor
            elif dcol == 1: src_c_slice = slice(0, padding)  # Right edge of neighbor
            else: src_c_slice = slice(0, n_src.width)  # Full width

            # Define destination slice in the padded array
            if drow == -1: dest_r_slice = slice(0, padding)  # Top slice of padded array
            elif drow == 1: dest_r_slice = slice(padded_shape[0] - padding, padded_shape[0])  # Bottom slice
            else: dest_r_slice = slice(padding, -padding)  # Middle (vertical)

            if dcol == -1: dest_c_slice = slice(0, padding)  # Left slice of padded array
            elif dcol == 1: dest_c_slice = slice(padded_shape[1] - padding, padded_shape[1])  # Right slice
            else: dest_c_slice = slice(padding, -padding)  # Middle (horizontal)

            # Read data from the source window and place it in the destination slice
            try:
                window = Window.from_slices(rows=src_r_slice, cols=src_c_slice)
                data = n_src.read(1, window=window)
                padded_dem[dest_r_slice, dest_c_slice] = data
            except Exception as e:
                print(f"Padding [WARNING]: Could not read from neighbor {neighbor_path.name}. Using zeros. Error: {e}")


    # Calculate the new transform for the padded array
    padded_transform = from_origin(
        transform.xoff - (padding * transform.a),
        transform.yoff - (padding * transform.e), # transform.e is negative
        transform.a,
        transform.e
    )

    return padded_dem, profile, padded_transform, nodata