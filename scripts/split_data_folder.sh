#!/bin/bash

# The folder containing the files you want to split.
SOURCE_DIR="../puerto_rico_data_strm3"
# The base name for the new subfolders.
DEST_DIR_PREFIX="batch"
# The maximum number of files to place in each subfolder.
MAX_FILES=1000

# Find all files in the source directory.
# Using 'find' is safer than 'ls' for filenames with spaces.
files_to_move=($(find "$SOURCE_DIR" -maxdepth 1 -type f))
total=${#files_to_move[@]}

echo

if [ $total -eq 0 ]; then
    echo "Done: No files found in '$SOURCE_DIR'."
    exit 0
fi

echo "Found $total files to split into folders of $MAX_FILES files each..."

file_count=0
folder_count=1
moved_count=0

# Loop through each file found.
for file_path in "${files_to_move[@]}"; do
    # Determine the current destination folder.
    dest_folder_name=$(printf "%s_%02d" "$DEST_DIR_PREFIX" "$folder_count")
    dest_path="$SOURCE_DIR/$dest_folder_name"

    # Create the destination folder if it doesn't exist.
    mkdir -p "$dest_path"

    # Move the file.
    mv "$file_path" "$dest_path"

    if [ $? -eq 0 ]; then
        # Increment the count of successfully moved files.
        ((moved_count++))
    else
        echo "ERROR: Failed to move $file_path"
    fi

    # Increment the counter and check if we need to switch to a new folder.
    ((file_count++))
    if [ $file_count -ge $MAX_FILES ]; then
        echo "Completed folder $dest_folder_name."
        file_count=0 # Reset the file counter for the new folder.
        ((folder_count++)) # Increment to the next folder number.
    fi
done

echo
echo "Done: Moved [$moved_count / $total] files into $folder_count subfolders."
echo