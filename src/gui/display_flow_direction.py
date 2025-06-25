# display_direction.py
# Generates a Folium map overlaying a flow-direction GeoTIFF using a hue wheel (HSV).

import sys
import io
import base64
from pathlib import Path

import rasterio
import numpy as np
import folium
from PIL import Image
import colorsys


def create_flow_dir_overlay(tif_path: Path,
                            output_html: Path = None,
                            opacity: float = 0.7,
                            zoom_start: int = 12):
    """
    Load a D-infinity flow-angle GeoTIFF, map angles to colors via HSV (hue=angle/360),
    overlay it on a Folium map, and save as HTML under outputs/flow_direction_display/.

    Parameters:
      tif_path      Path to input flow_angle.tif
      output_html   Path to write the output HTML map (optional)
      opacity       Overlay opacity (0.0–1.0)
      zoom_start    Initial Leaflet zoom level
    """
    # Determine project root and output directory
    project_root = Path.cwd()
    out_dir = project_root / "outputs" / "flow_direction_display"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Decide output HTML path
    if output_html:
        out_path = Path(output_html)
    else:
        stem = tif_path.stem
        out_path = out_dir / f"{stem}_flow_direction_map.html"

    # 1. Read flow-angle raster as masked array
    with rasterio.open(tif_path) as src:
        angle_ma = src.read(1, masked=True)  # values in degrees 0–360
        bounds = src.bounds  # left, bottom, right, top

    # 2. Prepare HSV -> RGBA image
    hue = angle_ma.data / 360.0
    mask = angle_ma.mask | np.isnan(angle_ma.data)

    rows, cols = hue.shape
    rgba = np.zeros((rows, cols, 4), dtype=np.uint8)

    # Vectorized loop over pixels
    for i in range(rows):
        for j in range(cols):
            if mask[i, j]:
                continue
            h = float(hue[i, j])
            r, g, b = colorsys.hsv_to_rgb(h, 1.0, 1.0)
            rgba[i, j, 0] = int(r * 255)
            rgba[i, j, 1] = int(g * 255)
            rgba[i, j, 2] = int(b * 255)
            rgba[i, j, 3] = 255  # opaque

    # 3. Create PNG overlay in-memory
    img = Image.fromarray(rgba, mode='RGBA')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    img_data = buf.read()
    img_b64 = base64.b64encode(img_data).decode('utf-8')
    img_uri = 'data:image/png;base64,' + img_b64

    # 4. Generate Folium map
    south, west, north, east = bounds.bottom, bounds.left, bounds.top, bounds.right
    center_lat = (south + north) / 2.0
    center_lon = (west + east) / 2.0
    m = folium.Map(location=[center_lat, center_lon], zoom_start=zoom_start)

    folium.raster_layers.ImageOverlay(
        image=img_uri,
        bounds=[[south, west], [north, east]],
        opacity=opacity,
        name='Flow Direction'
    ).add_to(m)

    folium.LayerControl().add_to(m)
    m.save(out_path)
    print(f"Map saved to {out_path}")
    return out_path


if __name__ == '__main__':
    if len(sys.argv) < 2 or len(sys.argv) > 3:
        print("Usage: python display_flow_direction.py <flow_angle.tif> [output.html]")
        sys.exit(1)
    tif = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) == 3 else None
    create_flow_dir_overlay(tif, output_html=out)
