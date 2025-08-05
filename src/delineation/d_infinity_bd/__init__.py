"""
__init__.py
~ Initialisation module for the d_infinity_bd (D-Infinity Basin Delineation) package.
Contains the main function for delineating drainage basins using the D-Infinity algorithm.
"""

from .dinf_basin_delineator import delineate_dinf_basins

__all__ = [
    "delineate_dinf_basins"
]
