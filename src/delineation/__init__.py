"""
__init__.py
~ Initialisation module for the delineation package.
Contains the main functions for delineating drainage basins using D8 and D-Infinity algorithms.
"""

from .d_8_bd import delineate_d8_basins
from .d_infinity_bd import delineate_dinf_basins

__all__ = [
    "delineate_d8_basins",
    "delineate_dinf_basins"
]
