from utils.paths import (PROJECT_ROOT, DATASETS_STRM3, DATA_DIR,
                        dataset_tif_count, is_dataset_downloaded)


def print_begin():
    """
    Print the welcome message and the purpose of the program.
    """
    print("\n\nHello! Welcome to the Drainage Basin Calculator (DBC)!")
    print("This program aims to calculate and plot drainage basins based off of elevation data contained in a dataset of GeoTIFF files.")
    print("The program will ask you to select a dataset and a pipeline order, and then will run the pipeline in the order you selected.")


def select_dataset():
    """
    Allow the user to select a dataset from the list of available datasets.
    Display if the dataset is downloaded.
    If it is not downloaded, then displays the size of the dataset, the size of the processed dataset,
    and the estimated time to download and process the dataset.
    """
    print("\nPlease select the dataset you would like to use:")
    print("NOTE: If the dataset you select is not currently downloaded, the program will download and process it for you (processing time excludes the time taken to run the pipeline).")

    for key, ds in DATASETS_STRM3.items():
        # Check if the dataset is downloaded
        downloaded = is_dataset_downloaded(key)

        # Check is the dataset contains the correct number of files
        correct_count = dataset_tif_count(key) >= ds.file_count

        # Check if the dataset is correct
        correct = downloaded and correct_count

        # Print the dataset information
        mark = "✓" if correct else " "
        line = f"{key}. [{mark}] {ds.name:<25}"
        if correct:
            line += "  (downloaded)"
        else:
            line += (
                f"  Raw: {ds.raw_size:.1f} GB | "
                f"Processed: {ds.processed_size:.1f} GB | "
                f"ETA: ~{ds.estimated_time:.0f} min"
            )
        print(line)

    # Print the custom dataset option
    custom_exists = (DATA_DIR).is_dir()
    custom_count = len(list(DATA_DIR.glob("*.tif")))
    mark = "✓" if custom_exists and custom_count > 0 else " "
    line = f"8. [{mark}] I have set a Custom Dataset (read the README.md for more information)"
    print(line)

    # Print the exit option
    print("9. Exit")

    # Get the user's choice
    while True:
        choice = input("\nEnter the number of the dataset you would like to use: ").strip()

        # Predefined STRM3 choice
        if choice in DATASETS_STRM3:
            break

        # Custom dataset choice
        if choice == "8":
            if not custom_exists:
                print("WARNING: Custom dataset not found. Please set a custom dataset first.")
                continue
            if custom_count == 0:
                print("WARNING: Custom dataset is empty. Please add some GeoTIFF files to the dataset first.")
                continue
            return "8"

        # Exit choice
        if choice == "9":
            return "9"

        print("Invalid choice. Please enter a valid number.\n")

    return choice


def select_pipeline_order():
    print("Please select the pipeline order you would like to use:")
    print("1. Depression Filling  -->  Stitching           -->  D8 Flow Direction, Accumulation and Delineation")
    print("2. Stitching           -->  Depression Filling  -->  D8 Flow Direction, Accumulation and Delineation")
    print("3. Depression Filling  -->  Stitching           -->  D-Infinity Flow Direction, Accumulation and Delineation")
    print("4. Stitching           -->  Depression Filling  -->  D-Infinity Flow Direction, Accumulation and Delineation")
    print("5. Exit")

    choice = input("Enter the number of the pipeline order you would like to use: ")
    while choice not in ["1", "2", "3", "4", "5"]:
        choice = input("Invalid choice. Please enter a valid number: ")

    return choice
