"""
tile_finder.py
~ Neighbouring Tile Name Finder
This module provides a function to find the filename of a neighbouring tile based on
the current tile's name and an offset. This is used in depression filling.
"""
import re

from pathlib import Path

from utils.constants import MAX_NORTH, MAX_SOUTH, MAX_EAST, MAX_WEST


def find_next_tile(current_tile: Path, offset: tuple) -> Path | None:
    """
    Calculates the filename of a neighbouring tile based on the current tile's name and an offset.
    """
    # Use regular expression to parse the filename.
    match = re.match(r"([NS])(\d{2})([EW])(\d{3})", current_tile.stem, re.IGNORECASE)
    if not match:
        return None

    # Extract the hemisphere and latitude/longitude values from the filename.
    hemi_lat, lat_str, hemi_lon, lon_str = match.groups()
    lat, lon = int(lat_str), int(lon_str)
    drow, dcol = offset

    # Convert to signed degrees
    signed_lat =  lat if hemi_lat == 'N' else -lat
    signed_lon =  lon if hemi_lon == 'E' else -lon

    # Apply offsets
    new_signed_lat = signed_lat - drow  # south is +drow
    new_signed_lon = signed_lon + dcol  # east is +dcol

    # Determine new hemisphere and absolute values
    new_hemi_lat = 'N' if new_signed_lat >= 0 else 'S'
    new_lat = abs(new_signed_lat)

    new_hemi_lon = 'E' if new_signed_lon >= 0 else 'W'
    # Normalise longitude into (-180,180)
    new_signed_lon = ((new_signed_lon + 180) % 360) - 180
    new_lon = abs(new_signed_lon)

    # Enforce bounds
    if new_hemi_lat == 'N':
        if not (0 <= new_lat <= MAX_NORTH):
            return None
    else:
        if not (1 <= new_lat <= MAX_SOUTH):
            return None

    if new_hemi_lon == 'E':
        if not (0 <= new_lon <= MAX_EAST):
            return None
    else:
        if not (1 <= new_lon <= MAX_WEST):
            return None

    # Format the new filename string
    neighbour_stem = f"{new_hemi_lat}{new_lat:02d}{new_hemi_lon}{new_lon:03d}"
    neighbour_name = neighbour_stem + current_tile.suffix

    return current_tile.parent / neighbour_name
