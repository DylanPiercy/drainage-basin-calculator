import io
import base64
from pathlib import Path

import folium
from PIL import Image

# TODO: Add full error handling and logging

def setup_out_path(in_path: Path, out_dir: Path, suffix: str) -> Path:
    """
    Create a standardized output HTML path in the given directory.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir / f"{in_path.stem}{suffix}"


def image_to_data_uri(img_array: object, mode: str = 'RGBA') -> str:
    """Encode a NumPy array as a PNG Data URI."""
    img = Image.fromarray(img_array, mode=mode) # type: ignore
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    data = base64.b64encode(buf.getvalue()).decode('utf-8')
    return f'data:image/png;base64,{data}'


def create_folium_map(bounds: list | None = None,
                      center: list | None = None,
                      zoom_start: int = 10) -> folium.Map:
    """Create a Folium map centered on the provided bounds or center point, with toggleable base layers."""
    map_center = center

    if bounds is not None:
        # Calculate center from bounds: [[south, west], [north, east]]
        south, west = bounds[0]
        north, east = bounds[1]
        map_center = [(south + north) / 2.0, (west + east) / 2.0]

    # Create the map with no default base tiles
    m = folium.Map(location=map_center, zoom_start=zoom_start, tiles=None)

    # Add OpenStreetMap as a base layer
    folium.TileLayer('OpenStreetMap', name='OpenStreetMap', control=True).add_to(m)

    # Add a blank ocean-blue map as a custom base layer
    # This uses a 1x1 blue PNG as a data URI for all tiles
    blue_tile = (
        'data:image/png;base64,'
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR4nGNgYAAAAAMAASsJTYQAAAAASUVORK5CYII='
    )
    folium.TileLayer(
        tiles=blue_tile,
        attr='Blank Map',
        name='Blank Map',
        overlay=False,
        control=True,
        show=False,
        min_zoom=0,
        max_zoom=22
    ).add_to(m)

    return m