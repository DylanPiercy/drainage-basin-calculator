import sys
import io
import base64
import rasterio
import folium
import numpy as np

from pathlib import Path
from PIL import Image


def _setup_out_path(tif_path: Path, output_html: Path = None) -> Path:
    """
    Determine and create the output HTML path for the map.
    """
    project_root = Path.cwd()
    out_dir = project_root / "outputs" / "flow_acc_maps"
    out_dir.mkdir(parents=True, exist_ok=True)

    if output_html:
        return Path(output_html)
    return out_dir / f"{tif_path.stem}_flow_acc_map.html"


def _load_accumulation_data(tif_path: Path):
    """
    Load flow-accumulation data from a GeoTIFF and return the data array,
    mask for invalid or zero values, and the spatial bounds.
    """
    with rasterio.open(tif_path) as src:
        acc_ma = src.read(1, masked=True)
        bounds = src.bounds

    data = acc_ma.data
    mask = acc_ma.mask | (data <= 0)
    return data, mask, bounds


def _normalize_log_scale(data: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Apply log(1 + x) scaling to the data, then normalize to [0,1]
    based on the valid (unmasked) values.
    """
    # Add 1 to avoid log(0)
    log_data = np.log1p(data)
    valid = ~mask

    if np.any(valid):
        vmin = np.nanmin(log_data[valid])
        vmax = np.nanmax(log_data[valid])
        if vmax > vmin:
            norm = (log_data - vmin) / (vmax - vmin)
        else:
            norm = np.zeros_like(log_data)
    else:
        norm = np.zeros_like(log_data)
    return np.clip(norm, 0, 1)


def _create_rgba_image(norm: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Map normalized values to a grayscale RGBA image (uint8 array),
    with alpha=0 where masked.
    """
    # Map normalized values to grayscale: darker = higher accumulation
    gray = (1.0 - norm) * 255
    gray_uint8 = np.nan_to_num(gray, nan=0).astype(np.uint8)

    # Create RGBA image: gray in R,G,B, alpha=0 for masked
    rows, cols = gray_uint8.shape
    rgba = np.zeros((rows, cols, 4), dtype=np.uint8)
    rgba[..., :3] = gray_uint8[..., None]
    rgba[..., 3] = np.where(mask, 0, 255)
    return rgba


def _image_to_data_uri(rgba: np.ndarray) -> str:
    """
    Encode an RGBA array as a PNG Data URI.
    """

    # # Create PNG overlay in-memory
    # img = Image.fromarray(rgba, mode='RGBA')
    # buf = io.BytesIO()
    # img.save(buf, format='PNG')
    # buf.seek(0)
    # img_data = buf.read()
    # img_b64 = base64.b64encode(img_data).decode('utf-8')
    # img_uri = 'data:image/png;base64,' + img_b64

    img = Image.fromarray(rgba, mode='RGBA')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)

    data = base64.b64encode(buf.getvalue()).decode('utf-8')
    return f'data:image/png;base64,{data}'


def _build_map(img_uri: str, bounds, opacity: float, zoom_start: int) -> folium.Map:
    """
    Create a Folium map with the image overlay.
    """
    south, west, north, east = bounds.bottom, bounds.left, bounds.top, bounds.right
    center_lat = (south + north) / 2.0
    center_lon = (west + east) / 2.0
    map = folium.Map(location=[center_lat, center_lon], zoom_start=zoom_start)

    folium.raster_layers.ImageOverlay(
        image=img_uri,
        bounds=[[south, west], [north, east]],
        opacity=opacity,
        name='Flow Accumulation'
    ).add_to(map)

    folium.LayerControl().add_to(map)

    return map


def create_acc_map(tif_path: Path,
                    output_html: Path = None,
                    opacity: float = 0.7,
                    zoom_start: int = 12
                ):
    """
    Load a flow-accumulation GeoTIFF, apply log-scaling, map to grayscale (dark=high),
    overlay it on a Folium map, and save as HTML under outputs/flow_accumulation_display/.
    """
    # Setup output directory and save path
    out_path = _setup_out_path(tif_path, output_html)

    # Load flow-accumulation data
    data, mask, bounds = _load_accumulation_data(tif_path)

    # Log-scale accumulation for visualization
    norm = _normalize_log_scale(data, mask)

    # Create RGBA image from normalized data
    rgba = _create_rgba_image(norm, mask)

    # Convert RGBA image to Data URI
    img_uri = _image_to_data_uri(rgba)

    # Generate Folium map
    map = _build_map(img_uri, bounds, opacity, zoom_start)

    map.save(out_path)
    print(f"Map saved to {out_path}")
    return out_path


if __name__ == '__main__':
    if len(sys.argv) < 2 or len(sys.argv) > 3:
        print("Usage: python display_flow_acc.py <flow_accumulation.tif> [output.html]")
        sys.exit(1)
    tif = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) == 3 else None
    create_acc_map(tif, output_html=out)
