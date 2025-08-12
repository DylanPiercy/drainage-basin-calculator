"""
Compare D8 and D-Infinity results to identify algorithm-specific issues
"""
import sys
import os
import numpy as np
import rasterio
from pathlib import Path

sys.path.append('src')

def compare_algorithms(dem_path: Path):
    """Compare D8 and D-Infinity results"""
    
    print("=== Algorithm Comparison ===")
    
    # Load DEM
    with rasterio.open(dem_path) as src:
        dem = src.read(1, masked=True)
        dem_data = dem.data
        dem_mask = dem.mask
        nodata = src.nodata
    
    # Load D8 results
    from utils.paths import D8_DIR_DIR, D8_ACC_DIR, D8_DIR_SUF, D8_ACC_SUF
    stem = dem_path.stem
    d8_dir_path = D8_DIR_DIR / f"{stem}{D8_DIR_SUF}"
    d8_acc_path = D8_ACC_DIR / f"{stem}{D8_ACC_SUF}"
    
    if not d8_dir_path.exists() or not d8_acc_path.exists():
        print("D8 results not found. Please run D8 algorithm first.")
        return
    
    with rasterio.open(d8_acc_path) as src:
        d8_acc = src.read(1, masked=True)
        d8_acc_data = d8_acc.data
        d8_acc_mask = d8_acc.mask
    
    # Load D-Infinity results
    from utils.paths import DINF_DIR_DIR, DINF_ACC_DIR, DINF_DIR_SUF, DINF_ACC_SUF
    dinf_dir_path = DINF_DIR_DIR / f"{stem}{DINF_DIR_SUF}"
    dinf_acc_path = DINF_ACC_DIR / f"{stem}{DINF_ACC_SUF}"
    
    if not dinf_dir_path.exists() or not dinf_acc_path.exists():
        print("D-Infinity results not found. Please run D-Infinity algorithm first.")
        return
    
    with rasterio.open(dinf_acc_path) as src:
        dinf_acc = src.read(1, masked=True)
        dinf_acc_data = dinf_acc.data
        dinf_acc_mask = dinf_acc.mask
    
    print(f"DEM shape: {dem_data.shape}")
    
    # Compare accumulation statistics
    print("\n=== Accumulation Comparison ===")
    
    # D8 stats
    d8_valid = d8_acc_data[~d8_acc_mask]
    if len(d8_valid) > 0:
        d8_min = np.min(d8_valid)
        d8_max = np.max(d8_valid)
        d8_mean = np.mean(d8_valid)
        print(f"D8 accumulation range: {d8_min:.2f} to {d8_max:.2f}")
        print(f"D8 mean accumulation: {d8_mean:.2f}")
    
    # D-Infinity stats
    dinf_valid = dinf_acc_data[~dinf_acc_mask]
    if len(dinf_valid) > 0:
        dinf_min = np.min(dinf_valid)
        dinf_max = np.max(dinf_valid)
        dinf_mean = np.mean(dinf_valid)
        print(f"D-Infinity accumulation range: {dinf_min:.2f} to {dinf_max:.2f}")
        print(f"D-Infinity mean accumulation: {dinf_mean:.2f}")
    
    # Compare high accumulation cells
    print("\n=== High Accumulation Comparison ===")
    
    high_threshold = 1000
    d8_high = np.sum((d8_acc_data > high_threshold) & ~d8_acc_mask)
    dinf_high = np.sum((dinf_acc_data > high_threshold) & ~dinf_acc_mask)
    
    print(f"D8 cells with accumulation > {high_threshold}: {d8_high}")
    print(f"D-Infinity cells with accumulation > {high_threshold}: {dinf_high}")
    
    # Compare low accumulation cells (potential dead ends)
    print("\n=== Dead End Comparison ===")
    
    low_threshold = 5.0
    d8_low = np.sum((d8_acc_data < low_threshold) & ~d8_acc_mask)
    dinf_low = np.sum((dinf_acc_data < low_threshold) & ~dinf_acc_mask)
    
    print(f"D8 cells with accumulation < {low_threshold}: {d8_low}")
    print(f"D-Infinity cells with accumulation < {low_threshold}: {dinf_low}")


if __name__ == "__main__":
    """
    Main entry point for the debugger
    """
    if len(sys.argv) != 3:
        print("Usage: python compare_algorithms.py <dem_dataset_name> <data_processing_order>")
        print("E.g. python compare_algorithms.py sao_tome_data_srtm3 stitched_filled")
        sys.exit(1)

    dataset_name = sys.argv[1]
    data_processing_order = sys.argv[2]
    if data_processing_order == "stitched_filled":
        dem_path = Path(f"{dataset_name}/filled/{dataset_name}_{data_processing_order}.tif")
    elif data_processing_order == "filled_stitched":
        dem_path = Path(f"{dataset_name}/stitched/{dataset_name}_{data_processing_order}.tif")
    else:
        print(f"Unknown data processing order: {data_processing_order}")
        print("Use: 'stitched_filled' or 'filled_stitched'")
        sys.exit(1)

    if not dem_path.exists():
        print(f"DEM file not found: {dem_path}")
        print("Please run the D-Infinity algorithm first.")
        sys.exit(1)

    compare_algorithms(dem_path)