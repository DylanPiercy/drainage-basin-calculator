"""Verify that VRT stitching preserves raster pixels and metadata."""

from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.errors import RasterioError
from rasterio.transform import from_origin

from config import Config, PathConfig
from data_processing import stitch_vrt


def test_stitch_vrt(tmp_path: Path) -> None:
    """Materialise two neighbouring tiles, retaining negative, zero and NoData cells."""
    nodata = -9999
    left = np.array([[-5, 0], [10, nodata]], dtype=np.float32)
    right = np.array([[20, 30], [40, 50]], dtype=np.float32)

    for name, values, west in (("left", left, 0), ("right", right, 2)):
        with rasterio.open(
            tmp_path / f"{name}.tif",
            "w",
            driver="GTiff",
            width=2,
            height=2,
            count=1,
            dtype="float32",
            crs="EPSG:4326",
            transform=from_origin(west, 2, 1, 1),
            nodata=nodata,
        ) as tile:
            tile.write(values, 1)

    vrt_path = tmp_path / "regional.vrt"
    vrt_path.write_text(
        """<VRTDataset rasterXSize="4" rasterYSize="2">
  <SRS>EPSG:4326</SRS>
  <GeoTransform>0,1,0,2,0,-1</GeoTransform>
  <VRTRasterBand dataType="Float32" band="1">
    <NoDataValue>-9999</NoDataValue>
    <SimpleSource>
      <SourceFilename relativeToVRT="1">left.tif</SourceFilename>
      <SourceBand>1</SourceBand>
      <SrcRect xOff="0" yOff="0" xSize="2" ySize="2"/>
      <DstRect xOff="0" yOff="0" xSize="2" ySize="2"/>
    </SimpleSource>
    <SimpleSource>
      <SourceFilename relativeToVRT="1">right.tif</SourceFilename>
      <SourceBand>1</SourceBand>
      <SrcRect xOff="0" yOff="0" xSize="2" ySize="2"/>
      <DstRect xOff="2" yOff="0" xSize="2" ySize="2"/>
    </SimpleSource>
  </VRTRasterBand>
</VRTDataset>""",
        encoding="utf-8",
    )

    config = Config(
        paths=PathConfig(
            dem_dataset_dir=tmp_path / "dems",
            wbm_dataset_dir=tmp_path / "wbms",
            processing_dir=tmp_path / "processing",
        )
    )
    output = config.stitched_dem_path("uk_ireland")
    output.parent.mkdir(parents=True)

    assert stitch_vrt(vrt_path, output, config=config) == output

    with rasterio.open(output) as stitched:
        assert stitched.driver == "GTiff"
        assert stitched.crs is not None and stitched.crs.to_epsg() == 4326
        assert stitched.transform == from_origin(0, 2, 1, 1)
        assert stitched.nodata == nodata
        assert stitched.dtypes == ("float32",)
        np.testing.assert_array_equal(stitched.read(1), np.hstack((left, right)))

    # Failed materialisation must not replace a previously completed raster.
    original = output.read_bytes()
    vrt_path.write_text("<invalid-vrt/>", encoding="utf-8")
    with pytest.raises(RasterioError):
        stitch_vrt(vrt_path, output, config=config)
    assert output.read_bytes() == original
    assert not list(output.parent.glob("stitch_*"))
