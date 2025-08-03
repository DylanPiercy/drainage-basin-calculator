"""
__init__.py
~ Initialisation file for the d_infinity package.
This file initialises the D-Infinity flow direction and accumulation algorithms.
"""

from .flow_dir_dinf import calc_flow_direction_dinf
from .flow_acc_dinf import calc_flow_accumulation_dinf

__all__ = [
    "calc_flow_direction_dinf",
    "calc_flow_accumulation_dinf"
]
