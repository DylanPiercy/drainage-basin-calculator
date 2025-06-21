#!/usr/bin/env bash
set -uo pipefail

DATA_DIR="data"
OUT_DIR="data/pitremoved"
TAUDEM_BIN="../TauDEM/bin/PitRemove"  # adjust if your TauDEM build lives elsewhere

# Create output dir
mkdir -p "$OUT_DIR"

# Gather all tifs
files=( "$DATA_DIR"/*.tif )
total=${#files[@]}

# Handle "no input files" case
if (( total == 0 )); then
  echo
  echo "No .tif files found in $DATA_DIR. Exiting."
  exit 1
fi

# Print total
echo
echo "Found $total .tif files in $DATA_DIR — Starting PitRemove processing..."

# Counter
success=0

trap 'echo; echo "Interrupted: [$success / $total] completed."; exit 1' SIGINT

# Main loop
for i in "${!files[@]}"; do
  idx=$(( i + 1 ))
  infile="${files[i]}"
  base=$(basename "$infile" .tif)
  outfile="$OUT_DIR/${base}_pr.tif"

  echo
  echo "[ $idx / $total ] PitRemove: $infile → $outfile"

  if "$TAUDEM_BIN" -z "$infile" -fel "$outfile"; then
    echo
    echo "Success: Processed file"
    ((success++))
  else
    echo
    echo "ERROR: Failed to process $infile"
  fi
done

echo
echo "Done: [$success / $total] files processed successfully."
echo "Processed files are located in $OUT_DIR."
