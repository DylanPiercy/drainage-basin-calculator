#!/usr/bin/env python3
"""
test_map.py

Utility script to open a blank Folium map centered on the geographic center of a DEM GeoTIFF.

Usage:
    python test_map.py <input_dem.tif> [output_html]

If no output_html is provided, the map will be written to 'outputs/test_map.html'.
"""
import sys
from pathlib import Path
import rasterio
import folium

def main():
    if not (2 <= len(sys.argv) <= 3):
        print("Usage: python test_map.py <input_dem.tif> [output_html]")
        sys.exit(1)

    dem_path = Path(sys.argv[1])
    out_html = Path(sys.argv[2]) if len(sys.argv) == 3 else Path('outputs') / 'tests' / 'test_map.html'

    # Ensure output directory exists
    out_html.parent.mkdir(parents=True, exist_ok=True)

    # Read DEM bounds
    with rasterio.open(dem_path) as src:
        bounds = src.bounds  # left, bottom, right, top

    # Compute center latitude and longitude
    west, south, east, north = bounds.left, bounds.bottom, bounds.right, bounds.top
    center_lat = (south + north) / 2.0
    center_lon = (west + east) / 2.0

    # Create blank Folium map centered on DEM
    m = folium.Map(location=[center_lat, center_lon], zoom_start=10, tiles='OpenStreetMap')

    # Save to HTML
    m.save(str(out_html))
    print(f"Blank map centered on DEM saved to {out_html}")

if __name__ == '__main__':
    main()
