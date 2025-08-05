"""
__init__.py
~ Initialisation module for the d_infinity package.
Contains the D-Infinity flow direction and accumulation algorithms.
"""

from .flow_dir_dinf import calc_flow_direction_dinf
from .flow_acc_dinf import calc_flow_accumulation_dinf

__all__ = [
    "calc_flow_direction_dinf",
    "calc_flow_accumulation_dinf"
]
