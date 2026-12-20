# Copernicus GLO-30 water body mask VRTs

## Installation

Copy this directory's VRTs and CSV into DBC's configured `wbm_dir`
(default `data/wbms`). All nine VRT files are ordinary files intended
to be committed to Git. No raster data is contained in them.

The global VRT references source tiles at `COP30_wbm/<filename>_WBM.tif`,
relative to the VRT itself. Create a directory symlink named
`COP30_wbm` beside the VRTs that points to the configured
`wbm_dataset_dir` on the data drive. For example, from the repository root:

    ln -s /path/to/data_drive/COP30_wbm data/wbms/COP30_wbm

If the link already exists, check that it points to the correct directory
rather than replacing it blindly. Add `/data/wbms/COP30_wbm` to .gitignore;
commit the actual VRTs and CSV, not this machine-specific link.

## Raster definitions

- `COP30_wbm.vrt`: global mosaic of all 26,475 WBM tiles.
- The other eight VRTs refer to the global WBM VRT, and use the corresponding
  DEM VRT's exact grid, extent and polygon cutline.
- All bands use Byte values: 0 = dry land, 1 = ocean, 2 = lake,
  3 = river, 255 = NoData (missing coverage or outside the cutline).
- Nearest-neighbour resampling preserves categorical mask values.
- Native tile size and placement follow the existing matching DEM source
  definitions. The real WBM tile dimensions/affine transforms must be
  checked locally before relying on these mosaics for analysis.

## Manifest

`cop30_wbm_2024_1.csv` retains the original remote object keys and measured
file sizes for all 26,475 masks (8.91141728 GB total, decimal).

The new `regions` column contains a semicolon-separated list of zero or more
DBC preset keys. Selection is based on intersection of each tile's original
global VRT source rectangle with the existing exact regional cutline, including
overlap at tile edges. Blank means the tile does not intersect any of the eight
regional presets. A global download uses every row, regardless of the value
in `regions`. Tiles can belong to more than one region.

| Region | Tiles | Bytes |
|---|---:|---:|
| `sao_tome_and_principe` | 2 | 821,848 |
| `puerto_rico` | 6 | 2,495,498 |
| `colorado` | 40 | 15,838,306 |
| `madagascar` | 75 | 35,093,764 |
| `uk_ireland` | 90 | 34,248,116 |
| `philippines` | 92 | 44,091,606 |
| `papua_new_guinea` | 163 | 74,248,136 |
| `australia` | 822 | 343,271,096 |
| `global` | 26,475 | 8,911,417,280 |

The existing downloader does not yet preserve the new column when writing
the manifest. Update its CSV model, load/save functions and region selection
before running it against this CSV.

## Validation

All VRTs were opened with GDAL 3.10.3 and compared with the original DEM VRT
metadata. The global source paths match every WBM manifest entry, and all
original CSV keys and byte sizes were preserved. Synthetic tiles verified
classes 0–3, unknown coverage returning 255, and exclusion of a point in
France by the UK/Ireland cutline. Actual WBM pixel values were not available
here and require local verification.

Example checks from the repository root:

    gdalinfo data/wbms/uk_ireland.vrt
    gdallocationinfo -wgs84 -valonly data/wbms/uk_ireland.vrt 0.2 52.5

A blank gdallocationinfo result at a NoData pixel is expected with some GDAL
versions. QGIS can open each VRT directly for visual inspection.
