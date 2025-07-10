import io
import base64
from pathlib import Path

import folium
from PIL import Image

from utils.paths import OUT_DIR

# TODO: Add full error handling and logging

def setup_out_path(in_path: Path, out_dir: Path, suffix: str) -> Path:
    """
    Create a standardized output HTML path in the given directory.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir / f"{in_path.stem}{suffix}"


def image_to_data_uri(img_array: object, mode: str = 'RGBA') -> str:
    """Encode a NumPy array as a PNG Data URI."""
    img = Image.fromarray(img_array, mode=mode)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    data = base64.b64encode(buf.getvalue()).decode('utf-8')
    return f'data:image/png;base64,{data}'


def create_folium_map(bounds: list = None,
                        center: list = None,
                        zoom_start: int = 10,
                        tiles: str = 'OpenStreetMap') -> folium.Map:
    """Create a Folium map centered on the provided bounds or center point."""
    map_center = center
    if bounds:
        # Calculate center from bounds: [[south, west], [north, east]]
        south, west = bounds[0]
        north, east = bounds[1]
        map_center = [(south + north) / 2.0, (west + east) / 2.0]

    if not map_center:
        raise ValueError("Either 'bounds' or 'center' must be provided to create a map.")

    return folium.Map(location=map_center, zoom_start=zoom_start, tiles=tiles)