"""
__init__.py
~ Initialisation module for the d_8 package.
Contains functions for calculating flow direction and flow accumulation using the D8 algorithm.
"""

from .flow_dir_d8 import calc_flow_direction_d8
from .flow_acc_d8 import calc_flow_accumulation_d8

__all__ = [
    "calc_flow_direction_d8",
    "calc_flow_accumulation_d8"
]
