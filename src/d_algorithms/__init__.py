"""
__init__.py
~ Initialisation file for the D-algorithms
Contains the D-algorithms' main functions (D8 and D-Infinity)
"""

from .d_8 import compute_d8
from .d_infinity import compute_d_inf

__all__ = [
    "compute_d8",
    "compute_d_inf"
]
