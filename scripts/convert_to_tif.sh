#!/bin/bash

# Process each .hgt folder (folder and .hgt deleted after conversion)


# --- Dependency Check ---
# if ! command -v gdal_translate &> /dev/null; then
#     echo "GDAL is not installed. Please install it to continue."
#     if [[ "$OSTYPE" == "linux-gnu"* ]]; then
#         echo "On Fedora/CentOS, you can install it with: sudo dnf install gdal gdal-libs"
#         echo "On Debian/Ubuntu, you can install it with: sudo apt-get install gdal-bin"
#     elif [[ "$OSTYPE" == "darwin"* ]]; then
#         echo "On macOS, you can install it with Homebrew: brew install gdal"
#     elif [[ "$OSTYPE" == "cygwin" ]] || [[ "$OSTYPE" == "msys" ]] || [[ "$OSTYPE" == "win32" ]]; then
#         echo "On Windows, you can install it from https://trac.osgeo.org/osgeo4w/"
#     fi
#     exit 1
# fi


DATA_DIR="../puerto_rico_data_strm3"
shopt -s nullglob  # So *.hgt expands to nothing if no matches

# Get list of files
hgt_files=("$DATA_DIR"/*.hgt)
total=${#hgt_files[@]}

if [ $total -eq 0 ]; then
  echo "Done: No .hgt files found in $DATA_DIR."
  exit 0
fi

echo
echo "Found $total .hgt files to convert to .tif ..."

count=1
success=0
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

echo
echo "Done: Converted [$success / $total] files."
echo