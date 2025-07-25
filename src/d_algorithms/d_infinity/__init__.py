"""
__init__.py
~ Initialisation file for the d_infinity package.
Contains the main function to compute the D-infinity flow algorithm.
"""

from .dinf_manager import compute_d_inf

__all__ = [
    "compute_d_inf"
]
