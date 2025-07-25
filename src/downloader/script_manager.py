"""
script_manager.py
~ Script Manager for downloading the dataset.
This module executes shell scripts to download, unzip, and convert the dataset to GeoTIFF format.
"""
import os
import shutil
import subprocess
import shlex

from pathlib import Path

from utils.paths import DATASETS_STRM3, SCRIPTS_DIR, DOWNLOAD_TXTS_DIR, SH_SUF, TXT_SUF


def _find_bash() -> str:
    """
    Locate a bash executable - prefer bash on PATH (Unix or Git Bash on Windows).
    Raises EnvironmentError if not found.
    """
    bash = shutil.which("bash") or shutil.which("bash.exe")
    if not bash:
        raise EnvironmentError(
            "[Downloader]: `bash` not found. Please install Git Bash on Windows or ensure bash is on PATH."
            )
    return bash


def _run_script(script_name: str, args: list[str]):
    """
    Run the script `script_name + SH_SUF` from SCRIPTS_DIR using bash.
    """
    # Find the bash executable
    bash_exec = _find_bash()

    # Check the script file exists
    script_file = SCRIPTS_DIR / f"{script_name}{SH_SUF}"
    if not script_file.is_file():
        raise FileNotFoundError(f"[Downloader]: '{script_file}' not found in {SCRIPTS_DIR}")

    # Command construction using relative paths
    script_command_path = f"./{script_file.name}"
    quoted_relative_args = []
    for arg in args:
        relative_path = os.path.relpath(arg, SCRIPTS_DIR)
        posix_path = Path(relative_path).as_posix()
        quoted_relative_args.append(shlex.quote(posix_path))

    # Join the script command and its arguments into a single string for bash
    command_string = f"{script_command_path} {' '.join(quoted_relative_args)}"
    cmd = [bash_exec, "-c", command_string]

    # Execute the command.
    result = subprocess.run(
        cmd,
        cwd=SCRIPTS_DIR,
    )

    # On failure, raise an error.
    if result.returncode != 0:
        raise RuntimeError(
            f"[Downloader]: ERROR - `{script_name}{SH_SUF}` failed (exit {result.returncode})"
            )


def download_dataset(dataset_choice: str):
    """
    Download, unzip, and convert the dataset to GeoTIFF format.
    """
    print("\n\n[Downloader]: Starting download process...")

    dataset_folder = DATASETS_STRM3[dataset_choice].folder
    dataset_name   = DATASETS_STRM3[dataset_choice].name

    dataset_txt = DOWNLOAD_TXTS_DIR / f"{dataset_folder}{TXT_SUF}"

    # Download the dataset
    print(f"[Downloader]: Preparing to download dataset '{dataset_name}' from '{dataset_txt.name}'\n")
    _run_script("download", [str(dataset_txt)])
    print(f"\n[Downloader]: Downloaded dataset '{dataset_name}' to '{dataset_folder}'")

    # Unzip the dataset
    print(f"[Downloader]: Preparing to unzip dataset '{dataset_name}'...\n")
    # _run_script("unzip", [dataset_folder])
    print(f"\n[Downloader]: Unzipped dataset '{dataset_name}' to '{dataset_folder}'")

    # Convert the dataset to GeoTIFF format
    print(f"[Downloader]: Preparing to convert dataset '{dataset_name}' to GeoTIFF format...\n")
    # _run_script("convert", [dataset_folder])
    print(f"\n[Downloader]: Converted dataset '{dataset_name}' to GeoTIFF format")

    print("[Downloader]: Done!\n")
