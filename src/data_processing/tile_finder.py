from pathlib import Path
from utils import (MAX_NORTH, MAX_SOUTH, MAX_LONG,
                   FILLED_DIR, FILLED_SUF)


def _calc_next_tile(current_tile, new_offset):
    """
    Find the next tile in the sequence based on the current tile's name.
    """
    # Extract the numeric part from the current tile name

    _validate_tile(current_tile)

    base_name = current_tile.stem.split('_')[0]

    base_lat = (base_name[0], int(base_name[1:3]))
    base_long = (base_name[3], int(base_name[4:7]))

    print(f"{base_lat[0]} {base_lat[1]}, {base_long[0]} {base_long[1]}")

    # Calculate the new latitude and longitude based on the offsets
    new_lat = (None, base_lat[1] + new_offset[0])
    new_long = (None, base_long[1] + new_offset[1])

    # Check if the new latitude and longitude are within valid ranges
    if base_lat[0] == 'N' and new_lat[1] > MAX_NORTH:
        return None  # Invalid latitude, cannot go further north

    elif base_lat[0] == 'N' and new_lat[1] < 0:
        new_lat = ('S', abs(new_lat[1]))

    elif base_lat[0] == 'S' and new_lat[1] > MAX_SOUTH:
        return None  # Invalid latitude, cannot go further south

    elif base_lat[0] == 'S' and new_lat[1] < 1:
        new_lat = ('N', abs(new_lat[1]))

    elif base_long[0] == 'E' and base_long[1] > MAX_LONG:
        base_long[0] = 'W'
        base_long[1] = MAX_LONG

    elif base_long[0] == 'E' and base_long[1] < 0:
        base_long[0] = 'W'
        base_long[1] = abs(base_long[1])

    elif base_long[0] == 'W' and base_long[1] > MAX_LONG:
        base_long[0] = 'E'
        base_long[1] = MAX_LONG

    elif base_long[0] == 'W' and base_long[1] < 1:
        base_long[0] = 'E'
        base_long[1] = abs(base_long[1])

    # Construct the new tile name
    next_tile_name = f"{new_lat[0]}{new_lat[1]:02d}{new_long[0]}{new_long[1]:03d}{FILLED_SUF}"
    
    # Return the full path to the next tile
    return FILLED_DIR / next_tile_name


def _validate_tile(tile_path):
    """
    Validate if the tile path exists and is a valid TIFF file.
    """
    if not Path(tile_path).exists():
        raise FileNotFoundError(f"Tile does not exist:\n   - {tile_path}")
    
    if tile_path is None or not tile_path.suffix.lower() == '.tif':
        raise ValueError(f"Tile is not a valid TIFF file:\n   - {tile_path}")
    
    return True


def find_next_tile(current_tile, offset):
    """
    Find the next tile based on the current tile and a specified offset.
    """
    next_tile = _calc_next_tile(current_tile, offset)

    _validate_tile(next_tile)

    return next_tile
