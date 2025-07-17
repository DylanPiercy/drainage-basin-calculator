import rasterio
import numpy as np
from rasterio.windows import Window
from pathlib import Path

from utils import (
    MAX_NORTH, MAX_SOUTH, MAX_LONG,
    FILLED_DIR, FILLED_SUF,
    nbr_offsets, read_dem
)


def _validate_tile(tile_path: Path) -> bool:
    """
    Validate if the tile path exists and is a valid TIFF file.
    """
    if not Path(tile_path).exists():
        raise FileNotFoundError(f"Tile does not exist:\n   - {tile_path}")
    if tile_path.suffix.lower() != '.tif':
        raise ValueError(f"Tile is not a valid TIFF file:\n   - {tile_path}")
    return True


def _calc_next_tile(current_tile: Path, new_offset: tuple) -> Path | None:
    # ... existing implementation unchanged ...
    pass  # placeholder for brevity


def find_next_tile(current_tile, offset):
    """
    Find the next tile based on the current tile and a specified offset.
    """
    return _calc_next_tile(current_tile, offset)


def read_tile_with_padding(tile_path):
    """
    Load a DEM tile and, where needed, pull a one-cell strip from neighbors.

    Returns:
      padded_dem : (nrows+2)x(ncols+2) numpy array
      transform  : Affine of the *original* tile
      profile    : rasterio profile of the *original* tile
    """
    dem, nodata, transform, profile = read_dem(tile_path)
    nrows, ncols = dem.shape

    # build padded canvas
    padded = np.full((nrows+2, ncols+2), nodata, dem.dtype)
    padded[1:-1, 1:-1] = dem

    # for each of the 8 neighbor offsets
    for drow, dcol in nbr_offsets:
        # slice of the *interior* border
        rows = 0 if drow == -1 else (nrows-1 if drow == 1 else slice(0, nrows))
        cols = 0 if dcol == -1 else (ncols-1 if dcol == 1 else slice(0, ncols))
        pad_r = 0 if drow == -1 else (nrows+1 if drow == 1 else slice(1, nrows+1))
        pad_c = 0 if dcol == -1 else (ncols+1 if dcol == 1 else slice(1, ncols+1))

        border = dem[rows, cols]
        # only fetch if there’s land (not nodata or zero) on that border
        if np.any((border != nodata) & (border != 0)):
            neigh = find_next_tile(tile_path, (drow, dcol))
            if neigh:
                with rasterio.open(neigh) as ns:
                    win = Window(
                        col_off = (ncols-1 if dcol == -1 else 0),
                        row_off = (nrows-1 if drow == -1 else 0),
                        width   = (1 if dcol != 0 else ncols),
                        height  = (1 if drow != 0 else nrows)
                    )
                    vals = ns.read(1, window=win)
                    # squeeze to match padded slice dimensions
                    vals = np.squeeze(vals)
                padded[pad_r, pad_c] = vals

    return padded, transform, profile
