"""
Top-level application to run D-infinity, delineate basins automatically,
and produce interactive maps without manual threshold input.
"""
import sys
from pathlib import Path
import rasterio
import numpy as np
from json import dump
from rasterio.features import shapes

from d_infinity.flow_direction import d_infinity_flow_direction
from d_infinity.flow_accumulation import flow_accumulation
from delineation.basin_delineation import delineate_basins
from gui.plot_geojson import plot_basins


def process_dem(filled_tif: Path, work_dir: Path):
    """
    1. Compute D-infinity flow direction & accumulation
    2. Save flow_angle & flow_accumulation in subfolders
    3. Automatically select channel threshold = max_accumulation - 1
    4. Delineate basins and save GeoJSON
    5. Generate Folium map
    """
    stem = filled_tif.stem  # e.g. 'N00E006_filled'

    # Read DEM as masked array, mask sea (<=0m)
    with rasterio.open(filled_tif) as src:
        dem_ma    = src.read(1, masked=True)
        nodata    = src.nodata
        mask_land = dem_ma.mask | (dem_ma.data <= 0)
        dem       = dem_ma.filled(nodata)
        transform = src.transform
        crs       = src.crs
        profile   = src.profile.copy()

    cellsize_x = transform.a
    cellsize_y = -transform.e

    # D-infinity flow directions & split-weights
    angle, li, lj, ui, uj, w_low, w_up = d_infinity_flow_direction(
        dem, cellsize_x, cellsize_y, nodata
    )

    # Flow accumulation
    acc = flow_accumulation(dem, nodata, li, lj, ui, uj, w_low, w_up)

    # Auto threshold: integer max_acc - 1
    land_acc = np.where(mask_land, 0, acc)
    max_acc  = int(np.nanmax(land_acc))
    threshold = max_acc - 1 if max_acc > 1 else 0
    print(f"Auto threshold set to {threshold} (max acc was {max_acc})")

    # Save flow angle & accumulation
    fd_dir = work_dir / "flow_direction"
    fa_dir = work_dir / "flow_accumulation"
    fd_dir.mkdir(parents=True, exist_ok=True)
    fa_dir.mkdir(parents=True, exist_ok=True)
    angle_tif = fd_dir / f"{stem}_flow_angle.tif"
    acc_tif   = fa_dir / f"{stem}_flow_acc.tif"

    profile.update(dtype=rasterio.float32, count=1, nodata=None)
    with rasterio.open(angle_tif, 'w', **profile) as dst:
        dst.write(angle.astype(rasterio.float32), 1)
    profile.update(dtype=rasterio.float64)
    with rasterio.open(acc_tif, 'w', **profile) as dst:
        dst.write(acc, 1)

    # Delineate basins
    labels = delineate_basins(
        dem, mask_land,
        li, lj, ui, uj,
        w_low, w_up,
        acc,
        threshold
    )

    # Polygonize to GeoJSON
    basin_dir = work_dir / "basins"
    basin_dir.mkdir(parents=True, exist_ok=True)
    basin_geo = basin_dir / f"{stem}_basins.geojson"
    features = []
    mask_shape = labels > 0
    for geom, val in shapes(
        labels.astype('int32'), mask=mask_shape, transform=transform
    ):
        features.append({
            'type': 'Feature',
            'properties': {'basin_id': int(val)},
            'geometry': geom
        })
    geojson = {
        'type': 'FeatureCollection',
        'crs': {'type': 'name', 'properties': {'name': crs.to_string()}},
        'features': features
    }
    with open(basin_geo, 'w') as f:
        dump(geojson, f)

    # Generate Folium map of basins
    map_dir = work_dir / "maps"
    map_dir.mkdir(parents=True, exist_ok=True)
    map_html = map_dir / f"{stem}_map.html"
    plot_basins(str(basin_geo), output_html=str(map_html))

    # Summary output
    print(f"✅ Processed {stem} with threshold {threshold}:")
    print(f"   • Flow angles:       {angle_tif.relative_to(work_dir)}")
    print(f"   • Flow accumulation: {acc_tif.relative_to(work_dir)}")
    print(f"   • Basin GeoJSON:     {basin_geo.relative_to(work_dir)}")
    print(f"   • Map HTML:          {map_html.relative_to(work_dir)}")


def main():
    project  = Path(__file__).resolve().parent.parent
    data_dir = project / "data" / "filled"
    work_dir = project / "outputs"
    work_dir.mkdir(exist_ok=True)

    dem_files = sorted(data_dir.glob("*.tif"))
    if not dem_files:
        print(f"No filled DEMs found in {data_dir}")
        sys.exit(1)

    for dem in dem_files:
        process_dem(dem, work_dir)


if __name__ == '__main__':
    main()
