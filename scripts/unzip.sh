# Unzip all zipped folders (deletes the zipped folder after inflating)
data_dir="../puerto_rico_data_strm3"

total=$(ls $data_dir/*.zip 2>/dev/null | wc -l)
count=0
unzipped=0

echo
echo "Found $total .zip files to unzip ..."

for zip in $data_dir/*.zip; do
  count=$((count + 1))
  echo
  echo "[$count / $total] Unzipping $zip ..."
  
  unzip -n "$zip" -d data/

  if [ $? -eq 0 ]; then
    unzipped=$((unzipped + 1))
    echo "Success: Successfully unzipped file - Deleting $zip"
    rm "$zip"
  else
    echo "ERROR: Failed to unzip $zip — NOT deleting"
  fi
done

echo
echo "Done: Unzipped [$unzipped / $total] files."
echo