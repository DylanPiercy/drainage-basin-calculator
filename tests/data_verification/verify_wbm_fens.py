"""
Inspect the Copernicus GLO-30 DEM and Water Body Mask around the Fens and Wash.

Run from the DBC project root:
    uv run tests/data_verification/verify_wbm_fens.py

Optional custom extent (west, south, east, north):
    uv run tests/data_verification/verify_wbm_fens.py --bounds -0.9 52.15 1.0 53.3

The script checks native tile alignment, reads the original rasters, and
writes diagnostic GeoTIFFs, an interactive HTML map and an alignment report.
No source tiles are modified and no depression filling is performed.
"""

import argparse
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import folium
import matplotlib
import numpy as np
import rasterio
from branca.element import Element, Figure
from folium.raster_layers import ImageOverlay
from rasterio.transform import array_bounds, from_bounds, from_origin
from rasterio.warp import Resampling, reproject, transform_bounds
from rasterio.windows import from_bounds as window_from_bounds

from config import Config, load_config

# ----------------------------------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FENS_BOUNDS = (-0.9, 52.15, 1.0, 53.3)
TILE_PATTERN = re.compile(r"([NS])(\d{2})_00_([EW])(\d{3})_00_DEM\.tif$")
WGS84 = "EPSG:4326"

LAND = 0
OCEAN = 1
LAKE = 2
RIVER = 3
UNKNOWN = 255

# ----------------------------------------------------------------------------------------------
# Source selection and validation
# ----------------------------------------------------------------------------------------------


def get_tile_pairs(config: Config, bounds: tuple[float, ...]) -> list[tuple[Path, Path]]:
    """Find the native DEM/WBM tile pairs intersecting the test extent."""
    west, south, east, north = bounds
    root = ET.parse(config.paths.global_dem_vrt).getroot()
    pairs = []
    seen = set()

    for element in root.findall(".//SourceFilename"):
        name = Path(element.text or "").name
        match = TILE_PATTERN.search(name)
        if match is None:
            raise ValueError(f"Unexpected source filename in global VRT: {name}")

        lat_hemi, lat, lon_hemi, lon = match.groups()
        tile_south = int(lat) * (-1 if lat_hemi == "S" else 1)
        tile_west = int(lon) * (-1 if lon_hemi == "W" else 1)
        if tile_west + 1 <= west or tile_west >= east or tile_south + 1 <= south or tile_south >= north:
            continue
        if name in seen:
            continue
        seen.add(name)

        dem = config.paths.dem_dataset_dir / name
        wbm = config.paths.wbm_dataset_dir / name.replace("_DEM.tif", "_WBM.tif")
        if not dem.is_file() or not wbm.is_file():
            raise FileNotFoundError(f"Missing DEM/WBM pair: {dem} | {wbm}")
        pairs.append((dem, wbm))

    if not pairs:
        raise ValueError("No source tiles intersect the test extent.")

    return pairs


def inspect_pair(dem, wbm) -> list[str]:
    """Compare native raster metadata before any resampling."""
    issues = []
    if dem.crs is None or dem.crs.to_epsg() != 4326:
        issues.append(f"DEM CRS is not WGS84: {dem.crs}")
    if wbm.crs != dem.crs:
        issues.append(f"CRS differs: {dem.crs} versus {wbm.crs}")
    if (dem.width, dem.height) != (wbm.width, wbm.height):
        issues.append(f"Dimensions differ: {dem.shape} versus {wbm.shape}")
    if not dem.transform.almost_equals(wbm.transform, precision=1e-9):
        issues.append(f"Affine transforms differ: {dem.transform} versus {wbm.transform}")
    if not np.allclose(tuple(dem.bounds), tuple(wbm.bounds), rtol=0, atol=1e-9):
        issues.append("Geographic bounds differ")
    if wbm.nodata in (LAND, OCEAN, LAKE, RIVER):
        issues.append(f"WBM declares a classification value as NoData: {wbm.nodata}")
    return issues


def test_grid(dem_path: Path, bounds: tuple[float, ...]):
    """Create a cropped test grid aligned to the first native DEM tile."""
    with rasterio.open(dem_path) as src:
        if src.crs is None or src.crs.to_epsg() != 4326:
            raise ValueError("Expected WGS84 geographic DEM.")
        if src.transform.b != 0 or src.transform.d != 0 or src.transform.a <= 0 or src.transform.e >= 0:
            raise ValueError("Expected a north-up, unrotated tile.")

        window = window_from_bounds(*bounds, transform=src.transform)
        left = math.floor(window.col_off)
        top = math.floor(window.row_off)
        right = math.ceil(window.col_off + window.width)
        bottom = math.ceil(window.row_off + window.height)
        x, y = src.transform * (left, top)

        transform = from_origin(
            x,
            y,
            src.transform.a,
            -src.transform.e,
        )
        return transform, (bottom - top, right - left)


# ----------------------------------------------------------------------------------------------
# Native rasters and diagnostic grid
# ----------------------------------------------------------------------------------------------


def build_rasters(pairs, bounds):
    """Mosaic the selected native tiles on one grid, preserving categorical WBM values."""
    transform, shape = test_grid(pairs[0][0], bounds)
    elevation = np.full(shape, np.nan, dtype=np.float32)
    water = np.full(shape, UNKNOWN, dtype=np.uint8)
    report = []

    for dem_path, wbm_path in pairs:
        with rasterio.open(dem_path) as dem, rasterio.open(wbm_path) as wbm:
            issues = inspect_pair(dem, wbm)
            status = "ALIGNED" if not issues else "REVIEW"
            report.append(f"{status}: {dem_path.name} ({dem.width} x {dem.height})")
            report.extend(f"  - {issue}" for issue in issues)
            print(f"{status}: {dem_path.name}")
            if dem.crs is None or wbm.crs is None:
                raise ValueError("Cannot overlay tiles without a coordinate reference system.")

            # Preserve the native DEM NoData. Do not use the elevation value to infer ocean.
            dem_data = dem.read(1, masked=True).astype(np.float32).filled(np.nan)
            dem_data[~np.isfinite(dem_data)] = np.nan

            # WBM class 0 is valid dry land, not NoData. Treat values outside 0–3 as unknown.
            raw_wbm = wbm.read(1)
            wbm_data = np.where(np.isin(raw_wbm, (LAND, OCEAN, LAKE, RIVER)), raw_wbm, UNKNOWN).astype(np.uint8)

            for source, data, output, nodata in (
                (dem, dem_data, elevation, np.nan),
                (wbm, wbm_data, water, UNKNOWN),
            ):
                reproject(
                    source=data,
                    destination=output,
                    src_transform=source.transform,
                    src_crs=source.crs,
                    src_nodata=nodata,
                    dst_transform=transform,
                    dst_crs=WGS84,
                    dst_nodata=nodata,
                    resampling=Resampling.nearest,
                    init_dest_nodata=False,
                )

    return elevation, water, transform, report


def write_raster(path: Path, data: np.ndarray, transform, nodata) -> None:
    """Save a diagnostic-only GeoTIFF without altering any original data."""
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=data.shape[0],
        width=data.shape[1],
        count=1,
        dtype=data.dtype,
        crs=WGS84,
        transform=transform,
        nodata=nodata,
        compress="deflate",
        tiled=True,
    ) as dst:
        dst.write(data, 1)


def summarise(elevation, water) -> list[str]:
    """Check classification coverage and below-sea-level land on the native test grid."""
    valid = np.isfinite(elevation)
    dry_negative = valid & (water == LAND) & (elevation < 0)
    dry_zero = valid & (water == LAND) & (elevation == 0)

    lines = [
        f"Valid elevation cells: {np.count_nonzero(valid):,}",
        f"Dry land (class 0): {np.count_nonzero(valid & (water == LAND)):,}",
        f"Ocean (class 1): {np.count_nonzero(valid & (water == OCEAN)):,}",
        f"Lakes (class 2): {np.count_nonzero(valid & (water == LAKE)):,}",
        f"Rivers (class 3): {np.count_nonzero(valid & (water == RIVER)):,}",
        f"Valid DEM cells with unknown mask: {np.count_nonzero(valid & (water == UNKNOWN)):,}",
        f"Dry land below sea level, retained: {np.count_nonzero(dry_negative):,}",
        f"Dry land at zero elevation, retained: {np.count_nonzero(dry_zero):,}",
    ]

    if dry_negative.any():
        lines.append(f"Lowest classified dry land: {elevation[dry_negative].min():.2f} m")

    return lines


# ----------------------------------------------------------------------------------------------
# Interactive visualisation
# ----------------------------------------------------------------------------------------------


def preview_grid(elevation, water, transform, maximum_size=2200):
    """Project a display-only copy to Web Mercator; analytical rasters remain native."""
    height, width = elevation.shape
    west, south, east, north = array_bounds(height, width, transform)
    xmin, ymin, xmax, ymax = transform_bounds(WGS84, "EPSG:3857", west, south, east, north)
    scale = maximum_size / max(xmax - xmin, ymax - ymin)
    cols = max(1, round((xmax - xmin) * scale))
    rows = max(1, round((ymax - ymin) * scale))
    projected = from_bounds(xmin, ymin, xmax, ymax, cols, rows)

    dem_preview = np.full((rows, cols), np.nan, dtype=np.float32)
    wbm_preview = np.full((rows, cols), UNKNOWN, dtype=np.uint8)

    for data, output, nodata in (
        (elevation, dem_preview, np.nan),
        (water, wbm_preview, UNKNOWN),
    ):
        reproject(
            source=data,
            destination=output,
            src_transform=transform,
            src_crs=WGS84,
            src_nodata=nodata,
            dst_transform=projected,
            dst_crs="EPSG:3857",
            dst_nodata=nodata,
            resampling=Resampling.nearest,
        )

    return dem_preview, wbm_preview, [[south, west], [north, east]]


def create_map(path: Path, elevation, water, transform) -> None:
    """Create toggleable overlays for the proposed ocean-only masking."""
    dem, wbm, bounds = preview_grid(elevation, water, transform)
    map_view = folium.Map(tiles="OpenStreetMap", control_scale=True)
    map_view.fit_bounds(bounds)

    # Elevation colour scale emphasises low-lying land and the Fens.
    scaled = np.clip((np.nan_to_num(dem, nan=-10.0) + 10) / 70, 0, 1)
    terrain = matplotlib.colormaps["terrain"](scaled, bytes=True)
    terrain[~np.isfinite(dem), 3] = 0
    ImageOverlay(
        terrain,
        bounds=bounds,
        name="Raw elevation (-10 to 60 m)",
        opacity=0.65,
        pixelated=True,
        show=True,
    ).add_to(map_view)

    def overlay(name, image, show=True):
        ImageOverlay(
            image,
            bounds=bounds,
            name=name,
            opacity=0.85,
            pixelated=True,
            show=show,
        ).add_to(map_view)

    def color_mask(mask, color):
        image = np.zeros((*mask.shape, 4), dtype=np.uint8)
        image[mask] = color
        return image

    classified = np.zeros((*wbm.shape, 4), dtype=np.uint8)
    classified[wbm == OCEAN] = (0, 55, 220, 255)
    classified[wbm == LAKE] = (0, 220, 180, 255)
    classified[wbm == RIVER] = (0, 200, 255, 255)
    overlay("WBM: ocean, lakes and rivers", classified, show=True)
    overlay("Proposed ocean-only mask", color_mask(wbm == OCEAN, (0, 55, 220, 255)), show=False)
    overlay(
        "Dry land below 0 m (retained)",
        color_mask(np.isfinite(dem) & (dem < 0) & (wbm == LAND), (232, 25, 165, 255)),
    )
    overlay(
        "Unknown WBM coverage",
        color_mask((wbm == UNKNOWN) & np.isfinite(dem), (255, 220, 0, 255)),
        show=False,
    )

    legend = """
    <div style="position:fixed;bottom:35px;left:15px;z-index:9999;background:white;
    padding:12px 15px;border:1px solid #aaa;border-radius:5px;font:14px sans-serif;">
    <b>Copernicus WBM</b><br>
    <span style="color:#0037dc">&#9632;</span> Ocean — mask<br>
    <span style="color:#00b894">&#9632;</span> Lake — retain<br>
    <span style="color:#00bfff">&#9632;</span> River — retain<br>
    <span style="color:#e819a5">&#9632;</span> Dry land below 0m — retain<br>
    <span style="color:#dfbd00">&#9632;</span> Unknown — review<br>
    <small>Dry land otherwise transparent. Toggle layers above.<br>
    Display resampled; use GeoTIFFs for exact pixels.</small>
    </div>
    """
    root = map_view.get_root()
    if isinstance(root, Figure):
        root.html.add_child(Element(legend))
    folium.LayerControl(collapsed=False).add_to(map_view)
    map_view.save(str(path))


# ----------------------------------------------------------------------------------------------
# Entry point
# ----------------------------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=PROJECT_ROOT / "config.toml")
    parser.add_argument(
        "--bounds", nargs=4, type=float, default=FENS_BOUNDS, metavar=("WEST", "SOUTH", "EAST", "NORTH")
    )
    args = parser.parse_args()

    bounds = tuple(args.bounds)
    west, south, east, north = bounds
    if not (-180 <= west < east <= 180 and -85 <= south < north <= 85):
        raise ValueError("Invalid test bounds.")

    config = load_config(args.config)
    output = config.paths.output_dir / "diagnostics" / "fens_wbm"
    output.mkdir(parents=True, exist_ok=True)

    pairs = get_tile_pairs(config, bounds)
    print(f"Checking {len(pairs)} native DEM/WBM pairs...")
    elevation, water, transform, report = build_rasters(pairs, bounds)

    # Diagnostic mask: 1 = ocean (excluded), 0 = retained, 255 = unknown.
    ocean_mask = np.where(water == UNKNOWN, UNKNOWN, (water == OCEAN).astype(np.uint8)).astype(np.uint8)
    write_raster(output / "fens_dem.tif", elevation, transform, np.nan)
    write_raster(output / "fens_wbm.tif", water, transform, UNKNOWN)
    write_raster(output / "fens_ocean_mask.tif", ocean_mask, transform, UNKNOWN)
    create_map(output / "fens_wbm.html", elevation, water, transform)

    statistics = summarise(elevation, water)
    report.extend(["", *statistics])
    (output / "alignment_report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")

    print("\n" + "\n".join(statistics))
    print(f"\nOpen: {output / 'fens_wbm.html'}")
    print(f"Report: {output / 'alignment_report.txt'}")
    if any(line.startswith("REVIEW") for line in report):
        print("WARNING: At least one native tile needs alignment/metadata review.")


if __name__ == "__main__":
    main()
