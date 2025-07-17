import sys
from pathlib import Path

from d_8 import compute_d8
from d_infinity import compute_d_inf
from delineation import delineate_d8_basin, delineate_dinf_basin
from gui import create_master_map

from utils.paths import DATA_DIR, FILLED_DIR, D8_DIR_DIR, D8_ACC_DIR, OUT_DIR
import rasterio
from rasterio.merge import merge


def _initialise_dirs():
    """
    Create the main directories for data, filled DEMs, and outputs.
    """
    DATA_DIR.mkdir(exist_ok=True)
    FILLED_DIR.mkdir(parents=True, exist_ok=True)
    D8_DIR_DIR.mkdir(parents=True, exist_ok=True)
    D8_ACC_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)


def _get_raw_dems():
    """
    Get all source DEMs from DATA_DIR.
    """
    dem_files = list(DATA_DIR.glob("*.tif"))
    if not dem_files:
        print(f"No DEM files found in {DATA_DIR}")
        sys.exit(1)
    return sorted(dem_files)


def _get_filled_tiles():
    """
    Get all filled DEM tiles from FILLED_DIR.
    """
    filled = list(FILLED_DIR.glob("*.tif"))
    if not filled:
        print(f"No filled DEM tiles found in {FILLED_DIR}")
        sys.exit(1)
    return sorted(filled)


def _mosaic_tiles(tiles, out_path):
    """
    Mosaic multiple GeoTIFF tiles into a single raster and write to out_path.
    """
    srcs = [rasterio.open(t) for t in tiles]
    arrs, transf = merge(srcs)
    meta = srcs[0].meta.copy()
    meta.update({
        'height': arrs.shape[1],
        'width' : arrs.shape[2],
        'transform': transf
    })
    with rasterio.open(out_path, 'w', **meta) as dst:
        dst.write(arrs)
    print(f"Written global mosaic: {out_path}")


def main():
    print("Starting the Drainage Basin Calculator...")

    to_use_d8 = True
    to_use_dinf = False

    _initialise_dirs()

    raw_tiles = _get_raw_dems()
    filled_tiles = _get_filled_tiles()

    tile_to_use = filled_tiles[0]
    raw_tile = raw_tiles[0]
    tile_name = raw_tile.name
    
    # global_dem = OUT_DIR / "filled_global.tif"
    # print(f"Creating global filled DEM mosaic: {global_dem.name}")
    # _mosaic_tiles(filled_tiles, global_dem)

    # Compute D8 on filled tiles
    if to_use_d8:
        # d8_dir_tiles = []
        # d8_acc_tiles = []
        # for tile in filled_tiles:
        print(f"Computing D8 for tile: {tile_to_use.name}")
        dir_path, acc_path = compute_d8(tile_to_use)
            # d8_dir_tiles.append(dir_path)
            # d8_acc_tiles.append(acc_path)

        # Stitch per-tile outputs
        # global_dir = OUT_DIR / "d8_direction_global.tif"
        # global_acc = OUT_DIR / "d8_accumulation_global.tif"
        # _mosaic_tiles(d8_dir_tiles, global_dir)
        # _mosaic_tiles(d8_acc_tiles, global_acc)

        # d8_basins = delineate_d8_basin(global_dir, global_acc, "Puerto_Rico")

        d8_basins = delineate_d8_basin(dir_path, acc_path, tile_name)

        try:
            create_master_map(
                dem_path=raw_tile,
                dir_path=dir_path,
                acc_path=acc_path,
                basins_path=d8_basins,
                method="d8"
            )
        except ValueError as e:
            print(f"Error: {e}")

    # Compute D-infinity on filled tiles and stitch similarly
    # if to_use_dinf:
    #     dinf_dir_tiles = []
    #     dinf_acc_tiles = []
    #     for tile in filled_tiles:
    #         print(f"Computing D-infinity for tile: {tile.name}")
    #         ddir, dacc = compute_d_inf(tile)
    #         dinf_dir_tiles.append(ddir)
    #         dinf_acc_tiles.append(dacc)
    #     global_dinf_dir = OUT_DIR / "dinf_direction_global.tif"
    #     global_dinf_acc = OUT_DIR / "dinf_accumulation_global.tif"
    #     _mosaic_tiles(dinf_dir_tiles, global_dinf_dir)
    #     _mosaic_tiles(dinf_acc_tiles, global_dinf_acc)

    print("Finished all computations and mosaics.")


if __name__ == '__main__':
    main()
