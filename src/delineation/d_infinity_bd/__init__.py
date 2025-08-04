"""
__init__.py
~ Initialisation file for the D-Infinity delineation package.
Contains the main function for delineating drainage basins using the D-Infinity algorithm.
"""

from .dinf_basin_delineator import delineate_dinf_basins

__all__ = [
    "delineate_dinf_basins"
]
