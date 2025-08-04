"""
__init__.py
~ Initialisation file for the delineation package.
Contains functions for delineating drainage basins using D8 and D-Infinity algorithms.
"""

from .d8_basin_delineator import delineate_d8_basins
from .dinf_basin_delineator import delineate_dinf_basins

__all__ = [
    "delineate_d8_basins",
    "delineate_dinf_basins"
]
