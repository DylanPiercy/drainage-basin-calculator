#!/bin/bash

# unzip.sh
# Unzips all zipped folders in a given directory and extracts the contents
# to the same directory.
# Deletes the zipped folder after inflating.
#
# Usage: ./unzip.sh <directory_with_zips>

# Check if the user has provided a directory with zips
if [ $# -ne 1 ]; then
  echo "Usage: $0 <directory_with_zips>"
  exit 1
fi

# Get the directory with zips
data_dir="$1"
base="$(basename "$data_dir")"

# Determine directory for downloads: parent of scripts directory
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
parent_dir="$(dirname "$script_dir")"

# Create the target directory
target_dir="$parent_dir/$base"

# Get the number of zips in the target directory
total=$(ls "$target_dir"/*.zip 2>/dev/null | wc -l)
count=0
unzipped=0

echo "Found $total .zip files to unzip in $target_dir ..."

# Unzip the zips
for zip in "$target_dir"/*.zip; do
  [ -e "$zip" ] || continue
  count=$((count + 1))
  echo
  echo "[$count / $total] Unzipping $zip ..."
  
  unzip -n "$zip" -d "$target_dir/"

  if [ $? -eq 0 ]; then
    unzipped=$((unzipped + 1))
    echo "Success: Successfully unzipped file - Deleting $zip"
    rm "$zip"
  else
    echo "ERROR: Failed to unzip $zip — NOT deleting"
  fi

done

# Print the number of zips unzipped
if [ $total -gt 0 ]; then
  echo
  echo "Done: Unzipped [$unzipped / $total] files."
  echo
fi
