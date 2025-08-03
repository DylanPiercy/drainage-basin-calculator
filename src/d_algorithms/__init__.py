"""
__init__.py
~ Initialisation file for the D-algorithms
Contains the D-algorithm manager function to compute flow direction and accumulation.
"""

from .d_manager import compute_d_alg

__all__ = [
    "compute_d_alg"
]
