"""
__init__.py
~ Initialisation file for the delineation package.
Contains functions for delineating drainage basins using D8 and D-Infinity algorithms.
"""

from .basin_delineator import delineate_basins

__all__ = [
    "delineate_basins"
]
