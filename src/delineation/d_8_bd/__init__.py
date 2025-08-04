"""
__init__.py
~ Initialisation file for the D8 delineation package.
Contains the main function for delineating drainage basins using the D8 algorithm.
"""

from .d8_basin_delineator import delineate_d8_basins

__all__ = [
    "delineate_d8_basins"
]
