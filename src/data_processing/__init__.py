"""
Package for DEM preprocessing
"""

from .depression_filling import process_dems
from .depression_filling import process_single_dem

__all__ = [
    "process_dems",
    "process_single_dem"
]