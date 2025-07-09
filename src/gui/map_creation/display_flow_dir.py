import sys
import io
import base64
import rasterio
import folium
import colorsys
import numpy as np

from pathlib import Path
from PIL import Image


def _setup_out_path(tif_path: Path, output_html: Path = None) -> Path:
    """
    Determine and create the output HTML path for the map.
    """
    project_root = Path.cwd()
    out_dir = project_root / "outputs" / "flow_dir_maps"
    out_dir.mkdir(parents=True, exist_ok=True)

    if output_html:
        return Path(output_html)
    return out_dir / f"{tif_path.stem}_flow_dir_map.html"


def _load_direction_data(tif_path: Path):
    """
    Load flow-direction angles (degrees 0–360) from a GeoTIFF,
    return hue array in [0,1], mask array, and spatial bounds.
    """
    with rasterio.open(tif_path) as src:
        angle_ma = src.read(1, masked=True)
        bounds = src.bounds
    data = angle_ma.data
    mask = angle_ma.mask | np.isnan(data)
    hue = (data % 360) / 360.0
    return hue, mask, bounds


def _convert_hue_to_rgba(hue: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Map hue values to an RGBA uint8 image, with full saturation/value
    and alpha=0 where masked.
    """
    rows, cols = hue.shape
    rgba = np.zeros((rows, cols, 4), dtype=np.uint8)

    # Vectorized conversion
    flat_hue = hue[~mask].ravel()
    rgbs = np.array([colorsys.hsv_to_rgb(h, 1.0, 1.0) for h in flat_hue])
    rgba_pixels = (rgbs * 255).astype(np.uint8)

    rgba[..., 3] = np.where(mask, 0, 255)
    rgba[..., :3][~mask] = rgba_pixels.reshape(-1, 3)

    return rgba


def _image_to_data_uri(rgba: np.ndarray) -> str:
    """
    Encode an RGBA array as a PNG Data URI.
    """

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
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode('utf-8')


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
        name='Flow Direction'
    ).add_to(map)

    folium.LayerControl().add_to(map)
    return map


def create_dir_map(tif_path: Path,
                            output_html: Path = None,
                            opacity: float = 0.7,
                            zoom_start: int = 12):
    """
    Load a flow-direction GeoTIFF, map angles to colors via HSV (hue=angle/360),
    overlay it on a Folium map, and save as HTML under outputs/flow_direction_display/.
    """
    # Setup output directory
    out_path = _setup_out_path(tif_path, output_html)

    # Read flow-direction raster as masked array
    hue, mask, bounds = _load_direction_data(tif_path)

    # Convert hue to RGBA
    rgba = _convert_hue_to_rgba(hue, mask)

    # rows, cols = hue.shape
    # rgba = np.zeros((rows, cols, 4), dtype=np.uint8)

    # # Vectorized loop over pixels
    # for i in range(rows):
    #     for j in range(cols):
    #         if mask[i, j]:
    #             continue
    #         h = float(hue[i, j])
    #         r, g, b = colorsys.hsv_to_rgb(h, 1.0, 1.0)
    #         rgba[i, j, 0] = int(r * 255)
    #         rgba[i, j, 1] = int(g * 255)
    #         rgba[i, j, 2] = int(b * 255)
    #         rgba[i, j, 3] = 255  # opaque

    # Create PNG overlay
    image_uri = _image_to_data_uri(rgba)

    # Generate Folium map
    map = _build_map(image_uri, bounds, opacity, zoom_start)

    map.save(out_path)
    print(f"Map saved to {out_path}")
    return out_path


if __name__ == '__main__':
    if len(sys.argv) < 2 or len(sys.argv) > 3:
        print("Usage: python display_flow_dir.py <flow_direction.tif> [output.html]")
        sys.exit(1)
    tif = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) == 3 else None
    create_dir_map(tif, output_html=out)
