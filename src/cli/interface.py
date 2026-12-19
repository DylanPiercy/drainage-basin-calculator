"""
interface.py
~ Command Line Interface
Contains functions to print output and get user input.
"""

from utils.paths import DATA_DIR, DATASETS_SRTM3, check_ds_downloaded


def print_begin():
    """
    Print the welcome message and the purpose of the program.
    """
    print("\nHello! Welcome to the Drainage Basin Calculator (DBC)!")
    print(
        "This program aims to calculate and plot drainage basins based off of "
        "elevation data contained in a dataset of GeoTIFF files."
    )
    print(
        "The program will ask you to select a dataset and a pipeline order, "
        "and then will run the pipeline in the order you selected."
    )


def select_dataset() -> str:
    """
    Allow the user to select a dataset from the list of available datasets.
    Display if the dataset is downloaded.
    If it is not downloaded, then displays the size of the dataset, the size of the processed dataset,
    and the estimated time to download and process the dataset.
    """
    print("\nWhat dataset would you like to use?")
    print(
        "NOTE: If the dataset you select is not currently downloaded, the program will download and process it for you"
        " (processing time excludes the time taken to run the pipeline)."
    )

    for key, ds in DATASETS_SRTM3.items():
        # Check if the dataset is downloaded
        try:
            downloaded = check_ds_downloaded(key)
        except KeyError:
            print(f"WARNING: Dataset {key} not found. Please check the dataset name and try again.")
            continue

        # Print the dataset information
        mark = "✓" if downloaded else " "
        line = f"{key}. [{mark}] {ds.name:<35}"
        if downloaded:
            line += "(downloaded)"
        else:
            line += (
                f"Disk Size (download size): ~{ds.disk_size:.2f} MB | "
                f"File Count: {ds.file_count} | "
                f"Estimated Download Time: ~{ds.estimated_time:.1f} min"
            )
        print(line)

    # Determine dynamic numbering
    custom_option_num = len(DATASETS_SRTM3) + 1
    exit_option_num = len(DATASETS_SRTM3) + 2

    # Print the custom dataset option
    custom_exists = (DATA_DIR).is_dir()
    custom_count = len(list(DATA_DIR.glob("*.tif"))) > 0
    mark = "✓" if custom_exists and custom_count else " "
    line = f"{custom_option_num}. [{mark}] I have set a Custom Dataset (read the README.md for more information)"
    print(line)

    # Print the exit option
    print(f"{exit_option_num}. Exit")

    # Get the user's choice
    while True:
        choice = input("\nEnter the number of the dataset you would like to use: ").strip()

        # Predefined SRTM3 choice
        if choice in DATASETS_SRTM3:
            break

        # Custom dataset choice
        if choice == f"{custom_option_num}":
            if not custom_exists:
                print("WARNING: Custom dataset not found. Please set a custom dataset first.")
                continue
            if custom_count == 0:
                print("WARNING: Custom dataset is empty. Please add some GeoTIFF files to the dataset first.")
                continue
            return f"{custom_option_num}"

        # Exit choice
        if choice == f"{exit_option_num}":
            return f"{exit_option_num}"

        print("Invalid choice. Please enter a valid number.\n")

    return choice


def select_pipeline_order() -> str:
    """
    The user can choose between four predefined pipeline orders, or exit the program.
    """
    print("\nWhat pipeline order would you like to use?")
    print("NOTE: Running the same pipeline on the same dataset will overwrite the previous results.")
    print("1. Depression Filling  -->  Stitching           -->  D8 Flow Direction, Accumulation and Delineation")
    print("2. Stitching           -->  Depression Filling  -->  D8 Flow Direction, Accumulation and Delineation")
    print(
        "3. Depression Filling  -->  Stitching           -->  D-Infinity Flow Direction, Accumulation and Delineation"
    )
    print(
        "4. Stitching           -->  Depression Filling  -->  D-Infinity Flow Direction, Accumulation and Delineation"
    )
    print("5. Exit")

    choice = input("\nEnter the number of the pipeline order you would like to use: ")
    while choice not in ["1", "2", "3", "4", "5"]:
        choice = input("Invalid choice. Please enter a valid number: ")

    return choice


def set_outlet_threshold() -> int:
    """
    Set the outlet threshold for the D-algorithm.
    """
    print("\nWould you like to set a custom outlet threshold?")
    print(
        "NOTE: This value represents the minimum number of cells that must flow to a cell to be considered an outlet."
    )
    while True:
        set_choice = input("\nPlease make your choice (y/n): ").strip().lower()
        if set_choice == "y":
            while True:
                value = input("\nEnter the outlet threshold for the D-algorithm (Default: 300, Min: 50): ")
                if value == "n":
                    return 0
                if value.isdigit() and int(value) > 50:
                    return int(value)
                print("Invalid choice. Please enter a valid number greater than 50; or 'n' to cancel.")
        elif set_choice == "n":
            return 0
        else:
            print("Invalid choice. Please enter 'y' or 'n'.")


def set_ocean_threshold() -> int:
    """
    Set the ocean threshold for the D-algorithm.
    """
    print("\nWould you like to set a custom ocean threshold?")
    print(
        "NOTE: This value represents the minimum number of cells that must be grouped at 0 elevation for an area"
        " to be considered an ocean."
    )
    while True:
        set_choice = input("\nPlease make your choice (y/n): ").strip().lower()
        if set_choice == "y":
            while True:
                value = input("\nEnter the ocean threshold for the D-algorithm (Default: 300, Min: 50): ")
                if value == "n":
                    return 0
                if value.isdigit() and int(value) > 50:
                    return int(value)
                print("Invalid choice. Please enter a valid number greater than 50; or 'n' to cancel.")
        elif set_choice == "n":
            return 0
        else:
            print("Invalid choice. Please enter 'y' or 'n'.")


def reprocess_data() -> bool:
    """
    Ask the user if they want to reprocess the data if it already exists.
    """
    print("\nThe filled and stitched data already exists. Would you like to reprocess it?")
    while True:
        set_choice = input("\nPlease make your choice (y/n): ").strip().lower()
        if set_choice == "y":
            return True
        elif set_choice == "n":
            return False
        else:
            print("Invalid choice. Please enter 'y' or 'n'.")
