from pathlib import Path
from utils import (MAX_NORTH, MAX_SOUTH, MAX_LONG,
                   FILLED_DIR, FILLED_SUF)


def _validate_tile(tile_path: Path) -> bool:
    """
    Validate if the tile path exists and is a valid TIFF file.
    """
    if not Path(tile_path).exists():
        raise FileNotFoundError(f"Tile does not exist:\n   - {tile_path}")
    
    if tile_path is None or not tile_path.suffix.lower() == '.tif':
        raise ValueError(f"Tile is not a valid TIFF file:\n   - {tile_path}")
    
    return True


def _calc_next_tile(current_tile: Path, new_offset: tuple) -> Path | None:
    """
    Find the next tile in the sequence based on the current tile's name.
    """
    # Ensure the current tile is a valid Path object
    _validate_tile(current_tile)

    # Remove the file extension by splitting the name
    base_name = current_tile.stem.split('_')[0]

    # TODO: Move to validation function
    # Check if the base name is in the expected format
    if not (len(base_name) == 7 and base_name[0] in 'NS' and base_name[3] in 'EW'):
        print(f"ERROR: Invalid tile name format: {current_tile.name}")
        return None

    # Extract latitude and longitude components
    lat_hemi = base_name[0]
    lat_val = int(base_name[1:3])
    lon_hemi = base_name[3]
    lon_val = int(base_name[4:7])

    # Convert to a simple signed coordinate system
    signed_lat = lat_val if lat_hemi == 'N' else -lat_val
    signed_lon = lon_val if lon_hemi == 'E' else -lon_val

    # Calculate the new latitude and longitude based on the offsets
    new_lat = signed_lat - new_offset[0]
    new_lon = signed_lon + new_offset[1]

    # Wrap longitude values to stay within valid range
    if new_lon > MAX_LONG:
        new_lon = -MAX_LONG
    elif new_lon < -MAX_LONG:
        new_lon = MAX_LONG

    # Validate new latitude against the SRTM mission limits
    if not (-MAX_SOUTH <= new_lat <= MAX_NORTH):
        # print(f"DEBUG: Latitude {new_lat} is outside valid SRTM range.")
        return None

    # Convert back to hemisphere and positive degree format
    new_lat_hemi = 'N' if new_lat >= 0 else 'S'
    new_lat_val = abs(new_lat)
    new_lon_hemi = 'E' if new_lon >= 0 else 'W'
    new_lon_val = abs(new_lon)

    # Construct the new tile name
    next_tile_name = f"{new_lat_hemi}{new_lat_val:02d}{new_lon_hemi}{new_lon_val:03d}{FILLED_SUF}"
    next_tile_path = FILLED_DIR / next_tile_name
    
    # Return the path of the next tile
    if next_tile_path.exists():
        return next_tile_path
    else:
        print(f"DEBUG: Next tile does not exist: {next_tile_path}")
        return None


def find_next_tile(current_tile, offset):
    """
    Find the next tile based on the current tile and a specified offset.
    """
    next_tile = _calc_next_tile(current_tile, offset)

    return next_tile
