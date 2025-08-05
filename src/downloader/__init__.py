"""
__init__.py
~ Initialisation module for the downloader package.
Contains the main function to download the dataset.
"""

from .script_manager import manage_dataset

__all__ = [
    "manage_dataset"
]
