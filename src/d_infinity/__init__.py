"""
Package for D-infinity flow algorithms
"""
# from .d_infinity import 
from .flow_direction import calc_flow_direction
from .flow_accumulation import calc_flow_accumulation

__all__ = [
    "calc_flow_direction",
    "calc_flow_accumulation"
]