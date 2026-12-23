# DBC — Copernicus GLO-30 regional VRTs

## Installation

Keep the eight regional VRTs alongside the global global.vrt in the configured `dem_dir` (by default `data/dems`). The COP30_hh entry is a symbolic link to the original DEM tiles in `dem_dataset_dir` on the data drive.

Expected layout:

    data/dems/
        global.vrt              (your existing global VRT)
        COP30_hh/                 (symbolic link to your GeoTIFF directory)
        sao_tome_and_principe.vrt
        puerto_rico.vrt
        colorado.vrt
        madagascar.vrt
        uk_ireland.vrt
        philippines.vrt
        papua_new_guinea.vrt
        australia.vrt

Each regional VRT references global.vrt by a relative path. The global VRT references tiles through the COP30_hh link, so VRTs do not need changes when this directory is renamed. No original elevation tiles are copied or changed. The global preset continues to use global.vrt itself.

## Region definitions

The included regional_boundaries.geojson shows the exact polygons used by the cutlines; it is not required at runtime. Sources: Natural Earth 1:10 million scale Admin 0 Countries and Admin 1 States/Provinces (public map data).

- Countries: https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-countries/
- States: https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-1-states-provinces/

UK and Ireland includes the UK and Republic of Ireland, not separate Crown Dependencies. Papua includes the Natural Earth Papua and Papua Barat regions of Indonesia, plus Papua New Guinea (including its islands). Australia includes the islands represented within the Natural Earth Australia feature. Natural Earth uses generalised coastlines and boundaries, not survey-grade boundaries at 30 m.

Each file uses a GDAL warped VRT with an embedded polygon cutline, a grid aligned to the supplied global VRT, nearest-neighbour resampling, EPSG:4326 and NoData -9999 outside the polygon. The underlying global VRT has one arc-second grid spacing but its native source tiles have varying longitude spacing and no declared global NoData; no ocean identification inside polygons is inferred from zero elevation.

| Region | VRT | Raster columns × rows | Full Float32 raster (GB, decimal) |
|---|---|---:|---:|
| São Tomé and Príncipe | sao_tome_and_principe.vrt | 3,605 × 6,033 | 0.09 |
| Puerto Rico | puerto_rico.vrt | 9,696 × 2,160 | 0.08 |
| Colorado, USA | colorado.vrt | 25,227 × 14,401 | 1.45 |
| Madagascar | madagascar.vrt | 26,213 × 49,159 | 5.15 |
| United Kingdom and Ireland | uk_ireland.vrt | 55,666 × 39,378 | 8.77 |
| Philippines | philippines.vrt | 34,787 × 59,281 | 8.25 |
| Indonesian Papua and Papua New Guinea | papua_new_guinea.vrt | 94,511 × 45,765 | 17.30 |
| Australia | australia.vrt | 166,274 × 163,838 | 108.97 |

## Validation and DBC considerations

All eight VRTs were opened with GDAL 3.10.3 against the supplied global VRT to verify dimensions, grid alignment and NoData metadata. Pixel-level tests used a synthetic constant raster on the identical global grid because the real GeoTIFFs were not supplied. Those tests verified the embedded cutlines, including northern France excluded from the UK/Ireland mask. Actual DEM elevation values and tile availability still need local verification.

For example, inspect the UK and Ireland VRT locally from `data/dems`:

    gdalinfo uk_ireland.vrt
    gdallocationinfo -wgs84 -valonly uk_ireland.vrt 1.62 50.72
    gdallocationinfo -wgs84 -valonly uk_ireland.vrt -1.5 52.5

The France point should return -9999. The Great Britain point should return an elevation.

Although a VRT is tiny, reading an entire regional raster can require substantial RAM. DBC's current full-array algorithms require substantially more memory than the Float32 raster figures above. Read windows or select smaller regions as needed. DBC also needs migration to support VRT inputs. Political boundaries truncate cross-border catchments: for hydrological accuracy, a buffered or broader hydrological analysis extent followed by clipping the output may be preferable, especially for Colorado.

No additional elevation downloads are needed if the source tiles are available locally.
