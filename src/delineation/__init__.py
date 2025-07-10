"""
Package for basin delineation routines
"""
from .d8_basin_delineation import delineate_d8_basin
from .dinf_basin_delineation import delineate_dinf_basin

__all__ = [
    "delineate_d8_basin",
    "delineate_dinf_basin"
]