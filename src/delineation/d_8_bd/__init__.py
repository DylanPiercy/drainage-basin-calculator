"""
__init__.py
~ Initialisation module for the d_8_bd (D8 Basin Delineation) package.
Contains the main function for delineating drainage basins using the D8 algorithm.
"""

from .d8_basin_delineator import delineate_d8_basins

__all__ = [
    "delineate_d8_basins"
]
