"""Verify block-based in-place ocean masking."""

from pathlib import Path
from xml.etree import ElementTree

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from config import Config, PathConfig
from data_processing import apply_ocean_mask


@pytest.fixture
def rasters(tmp_path: Path) -> tuple[Config, Path, Path, np.ndarray]:
    """Create a two-block DEM and an aligned WBM with all classifications."""
    config = Config(
        paths=PathConfig(
            dem_dataset_dir=tmp_path / "dems",
            wbm_dataset_dir=tmp_path / "wbms",
            wbm_dir=tmp_path / "wbm_vrts",
            processing_dir=tmp_path / "processing",
        )
    )
    dem_path = config.stitched_dem_path("uk_ireland")
    wbm_path = config.wbm_vrt_path("uk_ireland")
    wbm_tile = wbm_path.with_suffix(".tif")
    dem_path.parent.mkdir(parents=True)
    wbm_path.parent.mkdir(parents=True)

    # Negative and zero land elevations, ocean, inland water, unknown and NoData.
    elevations = np.tile(np.array([-5, 0, 0, 15, 20, 7, -9999, 12], dtype=np.float32), (16, 4))
    classes = np.tile(np.array([0, 0, 1, 2, 3, 255, 0, 1], dtype=np.uint8), (16, 4))

    for path, values, nodata in ((dem_path, elevations, -9999), (wbm_tile, classes, 255)):
        with rasterio.open(
            path,
            "w",
            driver="GTiff",
            width=32,
            height=16,
            count=1,
            dtype=values.dtype.name,
            crs="EPSG:4326",
            transform=from_origin(0, 2, 1 / 3600, 1 / 3600),
            nodata=nodata,
            tiled=True,
            blockxsize=16,
            blockysize=16,
        ) as dst:
            dst.write(values, 1)

    # Reference the mask tile through a VRT on exactly the same grid as the DEM.
    geotransform = ",".join(str(value) for value in from_origin(0, 2, 1 / 3600, 1 / 3600).to_gdal())
    wbm_path.write_text(
        f"""<VRTDataset rasterXSize="32" rasterYSize="16">
  <SRS>EPSG:4326</SRS>
  <GeoTransform>{geotransform}</GeoTransform>
  <VRTRasterBand dataType="Byte" band="1">
    <NoDataValue>255</NoDataValue>
    <SimpleSource>
      <SourceFilename relativeToVRT="1">{wbm_tile.name}</SourceFilename>
      <SourceBand>1</SourceBand>
      <SrcRect xOff="0" yOff="0" xSize="32" ySize="16"/>
      <DstRect xOff="0" yOff="0" xSize="32" ySize="16"/>
    </SimpleSource>
  </VRTRasterBand>
</VRTDataset>""",
        encoding="utf-8",
    )

    expected = elevations.copy()
    expected[classes == 1] = -9999
    return config, dem_path, wbm_path, expected


def test_apply_ocean_mask(rasters: tuple[Config, Path, Path, np.ndarray]) -> None:
    """Mask ocean cells only and reuse the completed in-place result."""
    config, dem_path, wbm_path, expected = rasters
    apply_ocean_mask(dem_path, wbm_path, config=config)

    with rasterio.open(dem_path) as dem:
        np.testing.assert_array_equal(dem.read(1), expected)
        assert dem.nodata == -9999
        assert dem.tags()["ocean_mask_status"] == "complete"

    apply_ocean_mask(dem_path, wbm_path, config=config)

    with rasterio.open(dem_path) as dem:
        np.testing.assert_array_equal(dem.read(1), expected)


def test_resume_ocean_mask(rasters: tuple[Config, Path, Path, np.ndarray]) -> None:
    """An interrupted run can be reapplied without changing non-ocean elevations."""
    config, dem_path, wbm_path, expected = rasters

    with rasterio.open(dem_path, "r+") as dem:
        dem.update_tags(ocean_mask_status="processing")
        _, window = next(dem.block_windows(1))
        dem.write(expected[:, :16], 1, window=window)

    apply_ocean_mask(dem_path, wbm_path, config=config)

    with rasterio.open(dem_path) as dem:
        np.testing.assert_array_equal(dem.read(1), expected)
        assert dem.tags()["ocean_mask_status"] == "complete"


def test_reject_misaligned_wbm(rasters: tuple[Config, Path, Path, np.ndarray]) -> None:
    """Reject misaligned masks before modifying the DEM or marking completion."""
    config, dem_path, wbm_path, _ = rasters

    tree = ElementTree.parse(wbm_path)
    geotransform = tree.getroot().find("GeoTransform")
    assert geotransform is not None
    geotransform.text = ",".join(str(value) for value in from_origin(1, 2, 1 / 3600, 1 / 3600).to_gdal())
    tree.write(wbm_path, encoding="utf-8")

    with rasterio.open(dem_path) as dem:
        original = dem.read(1)

    with pytest.raises(ValueError, match="not aligned"):
        apply_ocean_mask(dem_path, wbm_path, config=config)

    with rasterio.open(dem_path) as dem:
        np.testing.assert_array_equal(dem.read(1), original)
        assert "ocean_mask_status" not in dem.tags()
