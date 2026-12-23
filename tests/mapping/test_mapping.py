"""Verify map previews and their configured output paths."""

from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import Resampling

from config import Config, MappingConfig, PathConfig
from mapping import create_master_map
from mapping.map_creation.map_elevation import _apply_colormap, _normalise_elevation
from mapping.map_creation.mapping_utils import load_data


def test_load_data(tmp_path: Path) -> None:
    """Preserve valid zero and negative elevations, the mask and preview bounds."""
    path = tmp_path / "dem.tif"
    values = np.array([[-5, 0, 10, -9999], [1, 2, 3, 4]], dtype=np.float32)

    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=4,
        height=2,
        count=1,
        dtype="float32",
        crs="EPSG:3857",
        transform=from_origin(0, 60, 30, 30),
        nodata=-9999,
    ) as dst:
        dst.write(values, 1)

    data, mask, bounds = load_data(path)
    np.testing.assert_array_equal(data, values)
    np.testing.assert_array_equal(mask, values == -9999)

    rgba = _apply_colormap(_normalise_elevation(data, mask), mask)
    np.testing.assert_array_equal(rgba[..., 3], np.where(mask, 0, 255))

    preview, preview_mask, preview_bounds = load_data(path, max_dimension=2, resampling=Resampling.nearest)
    assert preview.shape == preview_mask.shape == (1, 2)
    assert preview_bounds == bounds

    # An entirely valid raster still returns an array-shaped mask.
    with rasterio.open(path, "r+") as dst:
        dst.write(np.zeros_like(values), 1)

    data, mask, _ = load_data(path)
    assert mask.shape == data.shape
    assert not mask.any()


def test_create_master_map(tmp_path: Path) -> None:
    """Write a configured HTML map when optional flow and basin layers are absent."""
    path = tmp_path / "dem.tif"
    values = np.array([[-5, 0], [10, -9999]], dtype=np.float32)

    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=2,
        height=2,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=from_origin(0, 52, 1 / 3600, 1 / 3600),
        nodata=-9999,
    ) as dst:
        dst.write(values, 1)

    config = Config(
        paths=PathConfig(
            dem_dataset_dir=tmp_path / "dems",
            wbm_dataset_dir=tmp_path / "wbms",
            processing_dir=tmp_path / "processing",
            output_dir=tmp_path / "outputs",
        ),
        mapping=MappingConfig(max_raster_dimension=4),
    )
    config.paths.maps_dir.mkdir(parents=True)

    create_master_map(path, method="d8", config=config)
    assert (config.paths.maps_dir / "dem_d8_map.html").is_file()
