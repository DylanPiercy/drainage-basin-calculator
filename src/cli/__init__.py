"""
__init__.py
~ Initialisation file for the cli package.
Contains functions from the cli.py module to print output and get user input.
"""

from .interface import print_begin, select_dataset, select_pipeline_order, set_outlet_threshold

__all__ = [
    "print_begin",
    "select_dataset",
    "select_pipeline_order",
    "set_outlet_threshold"
]