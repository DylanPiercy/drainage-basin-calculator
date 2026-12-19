"""Interactive input for the Drainage Basin Calculator."""

from typing import Literal

from config import Config
from config.datasets import DatasetConfig


def print_begin() -> None:
    """Display the welcome message."""
    print("\nHello! Welcome to the Drainage Basin Calculator (DBC)!")
    print(
        "This program aims to calculate and plot drainage basins based off of "
        "elevation data contained in a dataset of GeoTIFF files."
    )
    print("The program will ask you to select a regional Copernicus GLO-30 dataset, and drainage algorithm.")


# TODO: Add custom dataset options like legacy?
def select_dataset(config: Config) -> str:
    """Return the key of a selected, enabled dataset preset."""
    datasets: list[DatasetConfig] = [dataset for dataset in config.datasets if dataset.processing_enabled]

    print("\nSelect a dataset:")
    for number, dataset in enumerate(datasets, start=1):
        print(f"{number}. {dataset.name}")
    print("0. Exit")

    options = {str(number): dataset.key for number, dataset in enumerate(datasets, start=1)}

    while True:
        choice = input("\nEnter the number of the dataset you would like to use: ").strip()
        if choice == "0":
            raise KeyboardInterrupt
        if choice in options:
            return options[choice]
        print("Invalid dataset selection.")


def select_algorithm() -> Literal["d8", "dinf"]:
    """Return the selected drainage algorithm."""
    print("\nSelect a drainage algorithm:")
    print("1. D8\n2. D-Infinity\n0. Exit")

    while True:
        choice = input("Algorithm: ").strip()
        if choice == "1":
            return "d8"
        if choice == "2":
            return "dinf"
        if choice == "0":
            raise KeyboardInterrupt
        print("Invalid algorithm selection.")


def reprocess_data() -> bool:
    """
    Ask the user if they want to reprocess the data if it already exists.
    """
    while True:
        choice = input("\nProcessed data exists. Reprocess from the VRT? (y/n): ").strip().lower()
        if choice == "y":
            return True
        if choice == "n":
            return False
        print("Please enter y or n.")
