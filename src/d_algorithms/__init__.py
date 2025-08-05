"""
__init__.py
~ Initialisation module for the D-algorithms
Contains the D-algorithm manager function to compute flow direction and accumulation
for a chosen D-algorithm (D8 or D-Infinity).
"""

from .d_manager import compute_d_alg

__all__ = [
    "compute_d_alg"
]
