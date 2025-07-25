"""
__init__.py
~ Initialisation file for the downloader package.
Contains the main function to download the dataset.
"""

from .script_manager import download_dataset

__all__ = [
    "download_dataset"
]
