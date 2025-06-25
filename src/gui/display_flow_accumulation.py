# display_flow_accumulation.py
# Generates a Folium map overlaying a flow-accumulation GeoTIFF using a log-scaled grayscale.

import sys
import io
import base64
from pathlib import Path

import rasterio
import numpy as np
import folium
from PIL import Image


def create_flow_accum_overlay(tif_path: Path,
                              output_html: Path = None,
                              opacity: float = 0.7,
                              zoom_start: int = 12):
    """
    Load a flow-accumulation GeoTIFF, apply log-scaling, map to grayscale (dark=high),
    overlay it on a Folium map, and save as HTML under outputs/flow_accumulation_display/.

    Parameters:
      tif_path      Path to input flow_accumulation.tif
      output_html   Path to write the output HTML map (optional)
      opacity       Overlay opacity (0.0–1.0)
      zoom_start    Initial Leaflet zoom level
    """
    # Determine project root and output directory
    project_root = Path.cwd()
    out_dir = project_root / "outputs" / "flow_accumulation_display"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Decide output HTML path
    if output_html:
        out_path = Path(output_html)
    else:
        stem = tif_path.stem
        out_path = out_dir / f"{stem}_flow_accumulation_map.html"

    # 1. Read accumulation as masked array
    with rasterio.open(tif_path) as src:
        acc_ma = src.read(1, masked=True)
        bounds = src.bounds  # left, bottom, right, top

    # 2. Mask zeros and nodata to transparent
    data = acc_ma.data
    mask = acc_ma.mask | (data <= 0)

    # 3. Log-scale accumulation for visualization
    # add 1 to avoid log(0)
    log_data = np.log1p(data)
    # normalize to [0,1]
    vmin = np.nanmin(log_data[~mask]) if np.any(~mask) else 0
    vmax = np.nanmax(log_data[~mask]) if np.any(~mask) else 1
    norm = (log_data - vmin) / (vmax - vmin) if vmax > vmin else np.zeros_like(log_data)
    norm = np.clip(norm, 0, 1)

    # 4. Map to grayscale: darker = higher accumulation
    gray = (1.0 - norm) * 255
    gray_uint8 = np.nan_to_num(gray, nan=0).astype(np.uint8)

    # 5. Create RGBA image: gray in R,G,B, alpha=0 for masked
    rows, cols = gray_uint8.shape
    rgba = np.zeros((rows, cols, 4), dtype=np.uint8)
    rgba[..., 0] = gray_uint8
    rgba[..., 1] = gray_uint8
    rgba[..., 2] = gray_uint8
    rgba[..., 3] = np.where(mask, 0, 255)

    # 6. Create PNG overlay in-memory
    img = Image.fromarray(rgba, mode='RGBA')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    img_data = buf.read()
    img_b64 = base64.b64encode(img_data).decode('utf-8')
    img_uri = 'data:image/png;base64,' + img_b64

    # 7. Generate Folium map
    south, west, north, east = bounds.bottom, bounds.left, bounds.top, bounds.right
    center_lat = (south + north) / 2.0
    center_lon = (west + east) / 2.0
    m = folium.Map(location=[center_lat, center_lon], zoom_start=zoom_start)

    folium.raster_layers.ImageOverlay(
        image=img_uri,
        bounds=[[south, west], [north, east]],
        opacity=opacity,
        name='Flow Accumulation'
    ).add_to(m)

    folium.LayerControl().add_to(m)
    m.save(out_path)
    print(f"Map saved to {out_path}")
    return out_path


if __name__ == '__main__':
    if len(sys.argv) < 2 or len(sys.argv) > 3:
        print("Usage: python display_flow_accumulation.py <flow_accumulation.tif> [output.html]")
        sys.exit(1)
    tif = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) == 3 else None
    create_flow_accum_overlay(tif, output_html=out)
