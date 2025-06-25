# display_elevation.py
# Generates Folium maps overlaying GeoTIFF DEMs with darker shading for higher elevations,
# saving outputs to <project_root>/outputs/elevation_display/

import sys
import io
import base64
from pathlib import Path

import rasterio
import numpy as np
import folium
from PIL import Image


def create_elevation_overlay(tif_path: Path,
                             output_html: Path = None,
                             opacity: float = 0.7,
                             zoom_start: int = 12):
    """
    Load a DEM GeoTIFF, map elevations to a grayscale PNG (dark=high),
    overlay it on a Folium map, and save as HTML under outputs/elevation_display/.

    Parameters:
      tif_path      Path to input DEM (.tif)
      output_html   Path to write the output HTML map (optional)
      opacity       Overlay opacity (0.0–1.0)
      zoom_start    Initial Leaflet zoom level
    """
    # Determine project root as current working directory
    project_root = Path.cwd()
    out_dir = project_root / "outputs" / "elevation_display"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Determine output HTML path
    if output_html:
        out_path = Path(output_html)
    else:
        stem = tif_path.stem
        out_path = out_dir / f"{stem}_elevation_map.html"

    # 1. Read DEM
    with rasterio.open(tif_path) as src:
        dem = src.read(1)
        nodata = src.nodata
        bounds = src.bounds  # left, bottom, right, top

    # 2. Mask nodata and normalize to [0,1]
    dem_masked = np.where(dem == nodata, np.nan, dem)
    min_val = np.nanmin(dem_masked)
    max_val = np.nanmax(dem_masked)
    norm = (dem_masked - min_val) / (max_val - min_val)

    # 3. Invert for darker=high and scale to 0-255
    gray = (1.0 - norm) * 255
    gray_uint8 = np.nan_to_num(gray, nan=0).astype(np.uint8)

    # 4. Create grayscale PNG in-memory
    img = Image.fromarray(gray_uint8, mode='L')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    img_data = buf.read()
    img_b64 = base64.b64encode(img_data).decode('utf-8')
    img_uri = 'data:image/png;base64,' + img_b64

    # 5. Prepare map centered on DEM extent
    south, west, north, east = bounds.bottom, bounds.left, bounds.top, bounds.right
    center_lat = (south + north) / 2.0
    center_lon = (west + east) / 2.0
    m = folium.Map(location=[center_lat, center_lon], zoom_start=zoom_start)

    # 6. Add the DEM overlay
    folium.raster_layers.ImageOverlay(
        image=img_uri,
        bounds=[[south, west], [north, east]],
        opacity=opacity,
        name='Elevation'
    ).add_to(m)

    # 7. Layer control & save
    folium.LayerControl().add_to(m)
    m.save(out_path)
    print(f"Map saved to {out_path}")
    return out_path


if __name__ == '__main__':
    if not (2 <= len(sys.argv) <= 3):
        print("Usage: python display_elevation.py <dem.tif> [output.html]")
        sys.exit(1)
    dem_file = Path(sys.argv[1])
    out_file = Path(sys.argv[2]) if len(sys.argv) == 3 else None
    create_elevation_overlay(dem_file, output_html=out_file)