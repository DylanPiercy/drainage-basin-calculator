import sys
import io
import base64
import rasterio
import folium
import numpy as np
from pathlib import Path
from PIL import Image


def _setup_out_path(tif_path: Path, output_html: Path = None) -> Path:
    """Determine and create the output HTML path for the map."""
    project_root = Path.cwd()
    out_dir = project_root / "outputs" / "elevation_display"
    out_dir.mkdir(parents=True, exist_ok=True)

    if output_html:
        return Path(output_html)
    return out_dir / f"{tif_path.stem}_elevation_map.html"


def _load_elevation_data(tif_path: Path):
    """Load elevation data from a GeoTIFF and return the array, nodata value, and bounds."""
    with rasterio.open(tif_path) as src:
        dem = src.read(1)
        nodata = src.nodata
        bounds = src.bounds  # left, bottom, right, top
    return dem, nodata, bounds


def _normalize_elevation(dem: np.ndarray, nodata: float) -> np.ndarray:
    """Mask nodata values and normalize the elevation data to a [0, 1] range."""
    dem_masked = np.where(dem == nodata, np.nan, dem)
    min_val = np.nanmin(dem_masked)
    max_val = np.nanmax(dem_masked)

    if max_val > min_val:
        norm = (dem_masked - min_val) / (max_val - min_val)
    else:
        norm = np.zeros_like(dem_masked)
    return norm


def _create_image_uri(norm: np.ndarray) -> str:
    """
    Create a grayscale PNG from normalized data and encode it as a Data URI.
    Higher elevations are rendered as darker shades.
    """
    # Invert for darker=high and scale to 0-255
    gray = (1.0 - norm) * 255
    gray_uint8 = np.nan_to_num(gray, nan=0).astype(np.uint8)

    # Create grayscale PNG in-memory
    img = Image.fromarray(gray_uint8, mode='L')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    img_b64 = base64.b64encode(buf.getvalue()).decode('utf-8')
    return 'data:image/png;base64,' + img_b64


def _build_map(img_uri: str, bounds, opacity: float, zoom_start: int) -> folium.Map:
    """Create a Folium map and add the elevation image overlay."""
    south, west, north, east = bounds.bottom, bounds.left, bounds.top, bounds.right
    center_lat = (south + north) / 2.0
    center_lon = (west + east) / 2.0
    m = folium.Map(location=[center_lat, center_lon], zoom_start=zoom_start)

    folium.raster_layers.ImageOverlay(
        image=img_uri,
        bounds=[[south, west], [north, east]],
        opacity=opacity,
        name='Elevation'
    ).add_to(m)

    folium.LayerControl().add_to(m)
    return m


def create_elevation_overlay(tif_path: Path,
                            output_html: Path = None,
                            opacity: float = 0.7,
                            zoom_start: int = 12):
    """
    Load a DEM GeoTIFF, map elevations to a grayscale PNG (dark=high),
    overlay it on a Folium map, and save as HTML.
    """
    out_path = _setup_out_path(tif_path, output_html)
    dem, nodata, bounds = _load_elevation_data(tif_path)
    norm = _normalize_elevation(dem, nodata)
    img_uri = _create_image_uri(norm)
    map_obj = _build_map(img_uri, bounds, opacity, zoom_start)

    map_obj.save(out_path)
    print(f"Map saved to {out_path}")
    return out_path


if __name__ == '__main__':
    if not (2 <= len(sys.argv) <= 3):
        print("Usage: python display_elevation.py <dem.tif> [output.html]")
        sys.exit(1)
    dem_file = Path(sys.argv[1])
    out_file = Path(sys.argv[2]) if len(sys.argv) == 3 else None
    create_elevation_overlay(dem_file, output_html=out_file)
