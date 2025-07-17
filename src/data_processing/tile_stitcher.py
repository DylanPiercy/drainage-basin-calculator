import rasterio
from rasterio.merge import merge
from collections import defaultdict
from d_8.flow_acc_d8 import border_transfers


def resolve_intertile_accum(tile_to_acc_path):
    incoming = defaultdict(float)
    for src, (_, _), tgt, (ti,tj), flow in border_transfers:
        incoming[(tgt, ti, tj)] += flow
    # Apply to each target TIFF
    for (tif, i, j), total in incoming.items():
        with rasterio.open(tile_to_acc_path[tif], 'r+') as ds:
            arr = ds.read(1)
            arr[i, j] += total
            ds.write(arr, 1)


def mosaic_to_global(tile_paths, out_path, dtype, nodata):
    srcs = [rasterio.open(p) for p in tile_paths]
    arrs, transf = merge(srcs)
    meta = srcs[0].meta.copy()
    meta.update({
        'height': arrs.shape[1], 'width': arrs.shape[2],
        'transform': transf, 'dtype': dtype, 'nodata': nodata
    })
    with rasterio.open(out_path, 'w', **meta) as dst:
        dst.write(arrs)