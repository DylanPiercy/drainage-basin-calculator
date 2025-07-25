"""
script_manager.py
~ Script Manager for downloading the dataset.
This module executes shell scripts to download, unzip, and convert the dataset to GeoTIFF format.
"""

from utils.paths import (DATASETS_STRM3,
                        DOWNLOAD_TXTS_DIR,
                        TXT_SUF, HGT_SUF, ZIP_SUF,
                        check_ds_downloaded)

from .sc_helpers import (
    download_ds,
    unzip_ds,
    convert_ds
)


def manage_dataset(dataset_choice: str):
    """
    Download, unzip, and convert the dataset to GeoTIFF format.
    """
    print("\n\n[Downloader]: Starting download process...")

    dataset_info = DATASETS_STRM3[dataset_choice]

    dataset_folder = dataset_info.folder
    dataset_name   = dataset_info.name

    dataset_txt = DOWNLOAD_TXTS_DIR / f"{dataset_folder}{TXT_SUF}"

    zip_files_exist = check_ds_downloaded(dataset_choice, ZIP_SUF)
    hgt_files_exist = check_ds_downloaded(dataset_choice, HGT_SUF)

    # Download the dataset if the number of hgt or zip files does not match the dataset file count
    if not zip_files_exist and not hgt_files_exist:
        download_ds(dataset_name, dataset_txt, dataset_folder)
        unzip_ds(dataset_name, dataset_folder)
        convert_ds(dataset_name, dataset_folder)

    elif zip_files_exist and not hgt_files_exist:
        print(f"[Downloader]: Dataset '{dataset_name}' already downloaded; only unzipping and conversion must be executed.")
        unzip_ds(dataset_name, dataset_folder)
        convert_ds(dataset_name, dataset_folder)
    elif not zip_files_exist and hgt_files_exist:
        print(f"[Downloader]: Dataset '{dataset_name}' already downloaded and unzipped; only conversion must be executed.")
        convert_ds(dataset_name, dataset_folder)
    else:
        raise ValueError(
            f"[Downloader]: ERROR - Dataset folder '{dataset_folder}' contains both zip and hgt files.\n"
            "Please delete the dataset folder and try again."
            )

    print("[Downloader]: Done!\n")
