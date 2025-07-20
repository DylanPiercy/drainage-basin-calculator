# Process each .hgt folder (folder and .hgt deleted after conversion)

DATA_DIR="data"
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