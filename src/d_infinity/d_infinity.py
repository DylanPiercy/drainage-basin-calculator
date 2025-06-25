import sys
import rasterio
import numpy as np
from flow_direction import d_infinity_flow_direction
from flow_accumulation import flow_accumulation


def main(input_tif, out_angle_tif, out_acc_tif):
    with rasterio.open(input_tif) as src:
        dem = src.read(1)
        nodata = src.nodata
        transform = src.transform
        profile = src.profile.copy()

    cellsize_x = transform.a
    cellsize_y = -transform.e

    # compute flow dirs & weights
    angle, li, lj, ui, uj, w_low, w_up = \
        d_infinity_flow_direction(dem, cellsize_x, cellsize_y, nodata)

    # compute accumulation
    acc = flow_accumulation(dem, nodata, li, lj, ui, uj, w_low, w_up)

    # write flow angle
    profile.update(dtype=rasterio.float32, count=1, nodata=None)
    with rasterio.open(out_angle_tif, 'w', **profile) as dst:
        dst.write(angle.astype(np.float32), 1)

    # write accumulation
    profile.update(dtype=rasterio.float64)
    with rasterio.open(out_acc_tif, 'w', **profile) as dst:
        dst.write(acc, 1)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        print('Usage: python d_infinity.py <input.tif> <out_angle.tif> <out_acc.tif>')
    else:
        main(*sys.argv[1:])