#!/bin/bash

# convert_to_tif.sh
# Converts all .hgt files in a given directory to .tif files.
# Deletes the .hgt file after conversion.
#
# Usage: ./convert_to_tif.sh <directory_with_hgt_files>

# Check if the user has provided a directory with hgt files
if [ $# -ne 1 ]; then
    echo
    echo "Usage: $0 <directory_with_hgt_files>"
    echo
    exit 1
fi

# Get the directory with hgt files
data_dir="$1"
base="$(basename "$data_dir")"

# Determine the parent directory of the script
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
parent_dir="$(dirname "$script_dir")"

# Create the target directory
target_dir="$parent_dir/$base"

# Check if gdal_translate is installed
if ! command -v gdal_translate >/dev/null 2>&1; then
    echo "Error: gdal_translate (GDAL) is not installed."
    echo "Please read the README.md file for installation instructions."
    echo
    exit 1
fi

# Enable nullglob to expand *.hgt to nothing if no matches
shopt -s nullglob

# Get list of files
hgt_files=("$target_dir"/*.hgt)
total=${#hgt_files[@]}

# If no hgt files are found, exit
if [ $total -eq 0 ]; then
    echo "Done: No .hgt files found in $target_dir."
    exit 0
fi

echo "Found $total .hgt files to convert to .tif ..."

count=1
success=0

# Convert the hgt files to tif files
for hgt_file in "${hgt_files[@]}"; do
    tif_file="${hgt_file%.hgt}.tif"

    echo
    echo "[$count / $total] Converting $hgt_file → $tif_file ..."

    gdal_translate "$hgt_file" "$tif_file"

    if [ $? -eq 0 ]; then
        echo "Success: Converted file to .tif - Deleting $hgt_file"
        rm -f "$hgt_file"
        ((success++))
    else
        echo "ERROR: Conversion Failed for $hgt_file — NOT deleting"
    fi

    ((count++))
done

# Print the number of files converted
if [ $total -gt 0 ]; then
    echo
    echo "Done: Converted [$success / $total] files."
fi
