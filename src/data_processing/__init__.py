"""
__init__.py
~ Initialisation module for the data_processing package.
Contains main functions for filling depressions in DEMs and stitching tiles.
"""

from .depression_filler import fill_dems
from .ocean_masker import apply_ocean_mask
from .tile_stitcher import stitch_vrt

__all__ = [
    "apply_ocean_mask",
    "fill_dems",
    "stitch_vrt",
]
