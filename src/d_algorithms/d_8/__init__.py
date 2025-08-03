"""
__init__.py
~ Initialisation file for the d_8 package.
This file initialises the D8 flow direction and accumulation algorithms.
"""

from .flow_dir_d8 import calc_flow_direction_d8
from .flow_acc_d8 import calc_flow_accumulation_d8

__all__ = [
    "calc_flow_direction_d8",
    "calc_flow_accumulation_d8"
]
