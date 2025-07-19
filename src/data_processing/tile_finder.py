import re
import rasterio
import numpy as np

from pathlib import Path
from rasterio.windows import Window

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


def _calc_next_tile(current_tile: Path, offset: tuple) -> Path | None:
    """
    Calculates the filename of a neighboring tile based on the current tile's name and an offset.
    """
    # Use regular expression to parse the filename, e.g., N17W066.tif
    match = re.match(r"([NS])(\d{2})([EW])(\d{3})", current_tile.stem, re.IGNORECASE)
    if not match:
        print(f"WARNING: Could not parse tile name following standard format: {current_tile.name}")
        return None

    hemi_lat, lat_str, hemi_lon, lon_str = match.groups()
    lat = int(lat_str)
    lon = int(lon_str)
    drow, dcol = offset

    # Calculate new Latitude
    if hemi_lat.upper() == 'N':
        new_lat = lat - drow
    else:  # hemi_lat == 'S'
        new_lat = lat + drow

    new_hemi_lat = hemi_lat.upper()
    # Handle crossing the equator
    if new_lat < 0:
        new_lat = abs(new_lat) - 1
        new_hemi_lat = 'S' if hemi_lat.upper() == 'N' else 'N'
    
    # Calculate new Longitude
    if hemi_lon.upper() == 'E':
        new_lon = lon + dcol
    else:  # hemi_lon == 'W'
        new_lon = lon - dcol

    new_hemi_lon = hemi_lon.upper()
    # Handle crossing the prime/anti-meridian
    if new_lon < 0:
        new_lon = abs(new_lon) -1
        new_hemi_lon = 'E' if hemi_lon.upper() == 'W' else 'W'
    # Handle wrapping around the globe at longitude 180
    elif new_lon >= 180:
        new_lon = 179
        new_hemi_lon = 'W' if hemi_lon.upper() == 'E' else 'E'

    # Format the new filename string
    neighbor_stem = f"{new_hemi_lat}{new_lat:02d}{new_hemi_lon}{new_lon:03d}"
    neighbor_name = neighbor_stem + current_tile.suffix

    return current_tile.parent / neighbor_name


def find_next_tile(current_tile, offset):
    """
    Find the next tile based on the current tile and a specified offset.
    """
    return _calc_next_tile(current_tile, offset)
