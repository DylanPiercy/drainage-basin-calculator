"""
debug_dinf.py
Debug test to analyse D-Infinity flow direction and accumulation
"""
import sys
import rasterio
import numpy as np

from pathlib import Path

sys.path.append('src')


def analyze_flow_results(dem_path: Path, flow_dir_path: Path, flow_acc_path: Path):
    """
    Analyse flow direction and accumulation results to identify issues
    """
    print("=== Shape Analysis ===")

    # Load DEM
    with rasterio.open(dem_path) as src:
        dem = src.read(1, masked=True)
        dem_data = dem.data
        dem_mask = dem.mask
    
    # Load flow direction
    with rasterio.open(flow_dir_path) as src:
        flow_dir = src.read(1, masked=True)
        flow_dir_data = flow_dir.data
    
    # Load flow accumulation
    with rasterio.open(flow_acc_path) as src:
        flow_acc = src.read(1, masked=True)
        flow_acc_data = flow_acc.data
        flow_acc_mask = flow_acc.mask

    # Print file shapes
    print(f"DEM shape: {dem_data.shape}")
    print(f"Flow direction shape: {flow_dir_data.shape}")
    print(f"Flow accumulation shape: {flow_acc_data.shape}")
    
    # Analyse flow direction issues
    print("\n=== Flow Direction Analysis ===")
    
    rows, cols = dem_data.shape
    
    # Count interior cells with no flow direction
    interior_no_flow = 0
    interior_total = 0
    
    for i in range(1, rows-1):
        for j in range(1, cols-1):
            if not dem_mask[i, j]:
                interior_total += 1
                if np.isnan(flow_dir_data[i, j]):
                    interior_no_flow += 1
    
    print(f"Interior cells total: {interior_total}")
    print(f"Interior cells with no flow direction: {interior_no_flow}")
    
    # Analyse flow accumulation issues
    print("\n=== Flow Accumulation Analysis ===")
    
    # Find cells with very low accumulation
    valid_acc = flow_acc_data[~flow_acc_mask]
    if len(valid_acc) > 0:
        min_acc = np.min(valid_acc)
        max_acc = np.max(valid_acc)
        mean_acc = np.mean(valid_acc)
        print(f"Flow accumulation range: {min_acc:.2f} to {max_acc:.2f}")
        print(f"Mean flow accumulation: {mean_acc:.2f}")
        
        # Count cells with very low accumulation
        low_acc_threshold = 10.0
        low_acc_cells = np.sum((flow_acc_data < low_acc_threshold) & ~flow_acc_mask)
        print(f"Cells with accumulation < {low_acc_threshold}: {low_acc_cells}")
    
    # Find cells with high accumulation
    max_acc = 0.0
    if len(valid_acc) > 0:
        max_acc = np.max(valid_acc)
    
    high_acc_threshold = max_acc * 0.1 if max_acc > 0 else 1000
    high_acc_cells = np.sum((flow_acc_data > high_acc_threshold) & ~flow_acc_mask)
    print(f"Cells with accumulation above 10% of max (> {high_acc_threshold:.0f}): {high_acc_cells}")

    # Check cells near border (but not edge cells)
    print("\n=== Near-Border Analysis ===")
    
    # Look for cells within 50 pixels of the edge that should have high accumulation
    near_border_distance = 50
    near_border_cells = 0
    near_border_high_acc = 0
    
    for i in range(near_border_distance, rows-near_border_distance):
        for j in range(near_border_distance, cols-near_border_distance):
            if not dem_mask[i, j]:
                # Check if this cell is near an edge
                if (i <= near_border_distance or i >= rows-near_border_distance-1 or 
                    j <= near_border_distance or j >= cols-near_border_distance-1):
                    near_border_cells += 1
                    if not np.isnan(flow_acc_data[i, j]) and flow_acc_data[i, j] > high_acc_threshold:
                        near_border_high_acc += 1
    
    print(f"Cells near border: {near_border_cells}")
    print(f"Near-border cells with high accumulation: {near_border_high_acc}")
    
    # Check for cells that flow to themselves
    print("\n=== Self-Receiver Analysis ===")

    self_receivers=0
    low_self_receivers=0

    for i in range(1, rows-1):
        for j in range(1, cols-1):
            if dem_mask[i, j]:
                continue

            if np.isnan(flow_dir_data[i, j]):
                self_receivers+=1

                if flow_acc_data[i, j] <= (max_acc * 0.1):
                    low_self_receivers += 1

    print(f"Self-receiving cells: {self_receivers}")
    print(f"Self-receivers with accumulation less than 10% of max (< {max_acc * 0.1}): {low_self_receivers}")


def analyze_dem_edges(dem_path: Path):
    """
    Analyse the DEM edge data to understand boundary issues
    """
    print("=== DEM Edge Analysis ===")
    
    with rasterio.open(dem_path) as src:
        dem = src.read(1, masked=True)
        dem_data = dem.data
        dem_mask = dem.mask
    
    rows, cols = dem_data.shape
    print(f"DEM shape: {rows} x {cols}")
    
    # Check edge cells
    edge_cells_total = 0
    edge_cells_nodata = 0
    edge_cells_valid = 0
    
    for i in range(rows):
        for j in range(cols):
            if i == 0 or i == rows-1 or j == 0 or j == cols-1:
                edge_cells_total += 1
                if dem_mask[i, j]:
                    edge_cells_nodata += 1
                else:
                    edge_cells_valid += 1
    
    print(f"Total edge cells: {edge_cells_total}")
    print(f"Edge cells with nodata: {edge_cells_nodata}")
    print(f"Edge cells with valid data: {edge_cells_valid}")
    
    if edge_cells_valid == 0:        
        # Check if there are any valid cells near the edges
        near_edge_valid = 0
        for i in range(1, rows-1):
            for j in range(1, cols-1):
                if not dem_mask[i, j]:
                    # Check if this cell is near an edge
                    if i <= 10 or i >= rows-11 or j <= 10 or j >= cols-11:
                        near_edge_valid += 1
        
        print(f"Valid cells within 10 pixels of edge: {near_edge_valid}")


def main(dem_path: Path):
    """
    Main debugging function
    """
    # First analyze the DEM edges
    analyze_dem_edges(dem_path)
    
    # Check for D-Infinity output files
    from utils.paths import DINF_DIR_DIR, DINF_ACC_DIR, DINF_DIR_SUF, DINF_ACC_SUF
    
    stem = dem_path.stem
    flow_dir_path = DINF_DIR_DIR / f"{stem}{DINF_DIR_SUF}"
    flow_acc_path = DINF_ACC_DIR / f"{stem}{DINF_ACC_SUF}"
    
    if not flow_dir_path.exists():
        print(f"\nFlow direction file not found: {flow_dir_path}")
        print("Please run the D-Infinity algorithm first.")
        return
    
    if not flow_acc_path.exists():
        print(f"\nFlow accumulation file not found: {flow_acc_path}")
        print("Please run the D-Infinity algorithm first.")
        return
    
    print("\n" + "="*50)
    analyze_flow_results(dem_path, flow_dir_path, flow_acc_path)



if __name__ == "__main__":
    """
    Main entry point for the debugger
    """
    if len(sys.argv) != 3:
        print("Usage: python debug_dinf.py <dem_dataset_name> <data_processing_order>")
        print("E.g. python debug_dinf.py sao_tome_data_srtm3 stitched_filled")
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

    main(dem_path)
