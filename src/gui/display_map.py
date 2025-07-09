#!/usr/bin/env python3
import sys
import json
import io
import base64
from pathlib import Path

import folium
import rasterio
import numpy as np
from PIL import Image

def _load_accumulation_data(tif_path: Path):
    """
    Load flow-accumulation data from a GeoTIFF and return the data array,
    mask for invalid or zero values, and the spatial bounds.
    """
    with rasterio.open(tif_path) as src:
        acc_ma = src.read(1, masked=True)
        bounds = src.bounds
        raster_bounds = [[bounds.bottom, bounds.left], [bounds.top, bounds.right]]

    data = acc_ma.data
    mask = acc_ma.mask | (data <= 0)
    return data, mask, raster_bounds


def _normalize_log_scale(data: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Apply log(1 + x) scaling to the data, then normalize to [0,1]
    based on the valid (unmasked) values.
    """
    log_data = np.log1p(data)
    valid = ~mask

    if np.any(valid):
        vmin, vmax = np.nanmin(log_data[valid]), np.nanmax(log_data[valid])
        norm = (log_data - vmin) / (vmax - vmin) if vmax > vmin else np.zeros_like(log_data)
    else:
        norm = np.zeros_like(log_data)
    return np.clip(norm, 0, 1)


def _create_rgba_image(norm: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Map normalized values to a grayscale RGBA image (uint8 array),
    with alpha=0 where masked.
    """
    gray = (1.0 - norm) * 255
    gray_uint8 = np.nan_to_num(gray, nan=0).astype(np.uint8)

    rows, cols = gray_uint8.shape
    rgba = np.zeros((rows, cols, 4), dtype=np.uint8)
    rgba[..., :3] = gray_uint8[..., None]
    rgba[..., 3] = np.where(mask, 0, 255)
    return rgba


def _image_to_data_uri(rgba: np.ndarray) -> str:
    """
    Encode an RGBA array as a PNG Data URI.
    """
    img = Image.fromarray(rgba, mode='RGBA')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return f'data:image/png;base64,{base64.b64encode(buf.getvalue()).decode("utf-8")}'


def plot_combined_map(geojson_path: Path, acc_tif_path: Path, output_html: Path = None, tiles='OpenStreetMap', zoom_start=10):
    """
    Load a polygon GeoJSON and a flow accumulation GeoTIFF and plot them
    on a single Folium map with two layers, saving to HTML.
    """
    print(f"\nPlotting combined map for:\n  - {geojson_path}\n  - {acc_tif_path}")

    if not geojson_path.exists():
        raise FileNotFoundError(f"GeoJSON not found: {geojson_path}")
    if not acc_tif_path.exists():
        raise FileNotFoundError(f"Accumulation TIFF not found: {acc_tif_path}")

    # Process Flow Accumulation Raster
    acc_data, acc_mask, acc_bounds = _load_accumulation_data(acc_tif_path)
    normalized_acc = _normalize_log_scale(acc_data, acc_mask)
    rgba_acc = _create_rgba_image(normalized_acc, acc_mask)
    acc_uri = _image_to_data_uri(rgba_acc)

    # Create Map centered on the raster bounds
    center_lat = (acc_bounds[0][0] + acc_bounds[1][0]) / 2.0
    center_lon = (acc_bounds[0][1] + acc_bounds[1][1]) / 2.0
    m = folium.Map(location=[center_lat, center_lon], zoom_start=zoom_start, tiles=tiles)

    # Add Flow Accumulation Layer
    folium.raster_layers.ImageOverlay(
        image=acc_uri,
        bounds=acc_bounds,
        opacity=0.7,
        name='Flow Accumulation'
    ).add_to(m)

    # Add GeoJSON Basin Layer
    folium.GeoJson(
        str(geojson_path),
        name='Basins',
        style_function=lambda feat: {
            'fillColor': '#0077be',
            'color': '#003f5c',
            'weight': 1.5,
            'fillOpacity': 0.4,
        },
        tooltip=folium.GeoJsonTooltip(
            fields=['basin_id'],
            aliases=['Basin ID:'],
            localize=True
        )
    ).add_to(m)

    # Finalize and Save Map
    folium.LayerControl().add_to(m)

    if not output_html:
        project_root = Path.cwd()
        maps_dir = project_root / 'outputs' / 'maps'
        maps_dir.mkdir(parents=True, exist_ok=True)
        stem = geojson_path.stem.replace('_d8_basin', '').replace('_dinf_basin', '')
        output_html = maps_dir / f"{stem}_combined_map.html"

    m.save(str(output_html))
    print(f"Combined map saved to {output_html}")
    return m


if __name__ == '__main__':
    if len(sys.argv) < 3 or len(sys.argv) > 4:
        print("Usage: python plot_combined_map.py <basins.geojson> <flow_accumulation.tif> [output.html]")
        sys.exit(1)

    geojson_file = Path(sys.argv[1])
    acc_tif_file = Path(sys.argv[2])
    output_html = Path(sys.argv[3]) if len(sys.argv) == 4 else None

    plot_combined_map(geojson_file, acc_tif_file, output_html)