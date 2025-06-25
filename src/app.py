#!/usr/bin/env python3
import sys
from pathlib import Path
import rasterio
from d_infinity.flow_direction import d_infinity_flow_direction
from d_infinity.flow_accumulation import flow_accumulation
from delineation.basin_delineation import delineate_basins
from gui.map import plot_basins


def process_dem(filled_tif: Path,
                work_dir: Path,
                threshold: float):
    """
    For one filled DEM:
      1. Run D-infinity → flow_angle.tif & flow_acc.tif
      2. Delineate basins → basin_<stem>.geojson
      3. Plot → map_<stem>.html
    """
    stem = filled_tif.stem  # e.g. 'N00E006_filled'

    fd_dir = work_dir / "flow_direction"
    fa_dir = work_dir / "flow_accumulation"
    bg_dir = work_dir / "basins"
    map_dir = work_dir / "maps"

    fd_dir.mkdir(parents=True, exist_ok=True)
    fa_dir.mkdir(parents=True, exist_ok=True)
    bg_dir.mkdir(parents=True, exist_ok=True)
    map_dir.mkdir(parents=True, exist_ok=True)

    angle_tif = fd_dir / f"{stem}_flow_angle.tif"
    acc_tif   = fa_dir / f"{stem}_flow_acc.tif"
    basin_geo = bg_dir / f"{stem}_basin.geojson"
    map_html  = map_dir / f"{stem}_map.html"

    # --- 1. Load DEM and grab metadata/profile
    with rasterio.open(filled_tif) as src:
        dem       = src.read(1)
        nodata    = src.nodata
        transform = src.transform
        crs       = src.crs
        profile   = src.profile.copy()

    cellsize_x = transform.a
    cellsize_y = -transform.e

    # --- 2. D-infinity flow directions & split-weights
    angle, li, lj, ui, uj, w_low, w_up = d_infinity_flow_direction(
        dem, cellsize_x, cellsize_y, nodata
    )

    # --- 3. Flow accumulation
    acc = flow_accumulation(dem, nodata, li, lj, ui, uj, w_low, w_up)

    # --- 4. Write flow_angle.tif
    profile.update(dtype=rasterio.float32, count=1, nodata=None)
    with rasterio.open(angle_tif, 'w', **profile) as dst:
        dst.write(angle.astype(rasterio.float32), 1)

    # --- 5. Write flow_acc.tif
    profile.update(dtype=rasterio.float64)
    with rasterio.open(acc_tif, 'w', **profile) as dst:
        dst.write(acc, 1)

    # --- 6. Delineate basins (labels array)
    # --- 6. Delineate basins (new signature)
    labels = delineate_basins(
        dem, nodata,
        li, lj, ui, uj,    # your two receiver arrays
        w_low, w_up,       # the two split-weight arrays
        acc,               # flow accumulation
        threshold          # channel threshold
    )


    # --- 7. Write GeoJSON
    basin_geo.parent.mkdir(parents=True, exist_ok=True)
    from json import dump
    from rasterio.features import shapes

    mask = labels > 0
    features = []
    for geom, val in shapes(labels.astype('int32'), mask=mask, transform=transform):
        features.append({
            "type": "Feature",
            "properties": {"basin_id": int(val)},
            "geometry": geom
        })

    geojson = {
        "type": "FeatureCollection",
        "crs": {"type": "name", "properties": {"name": crs.to_string()}},
        "features": features
    }
    with open(basin_geo, 'w') as f:
        dump(geojson, f)

    # --- 8. Render map
    plot_basins(str(basin_geo), output_html=str(map_html))

    print(f"✅ Completed {stem}:")
    print(f"   • Angles → {angle_tif.name}")
    print(f"   • Accum. → {acc_tif.name}")
    print(f"   • Basins → {basin_geo.name}")
    print(f"   • Map    → {map_html.name}")


def main():
    if len(sys.argv) != 2:
        print("Usage: python app.py <accumulation_threshold>")
        sys.exit(1)

    threshold = float(sys.argv[1])
    project  = Path(__file__).resolve().parent.parent
    data_dir = project / "data" / "filled"
    work_dir = project / "outputs"
    work_dir.mkdir(exist_ok=True)

    dem_files = sorted(data_dir.glob("*.tif"))
    if not dem_files:
        print("No filled DEMs found in", data_dir)
        sys.exit(1)

    for dem in dem_files:
        process_dem(dem, work_dir, threshold)


if __name__ == "__main__":
    main()
