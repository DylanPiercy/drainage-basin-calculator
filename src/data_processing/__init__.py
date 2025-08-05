"""
__init__.py
~ Initialisation module for the data_processing package.
Contains main functions for filling depressions in DEMs and stitching tiles.
"""

from .depression_filler import fill_dems
from .tile_stitcher import stitch_tiles

__all__ = [
    "fill_dems",
    "stitch_tiles"
]
