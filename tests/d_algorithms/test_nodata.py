"""Verify NoData masks are read directly from validated rasters."""

from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from d_algorithms.d_utils import read_dem
from data_processing.depression_filler import _validate_filled_dem
from delineation.shared_bd_helpers import load_geotiffs


def _write_raster(path: Path, values: np.ndarray, nodata: float = -32768.0) -> None:
    """Write a synthetic raster with a declared NoData value."""
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=values.shape[1],
        height=values.shape[0],
        count=1,
        dtype=values.dtype.name,
        crs="EPSG:4326",
        transform=from_origin(0, 2, 1 / 3600, 1 / 3600),
        nodata=nodata,
    ) as dst:
        dst.write(values, 1)


@pytest.mark.parametrize("has_nodata", [True, False])
def test_read_nodata_mask(tmp_path: Path, has_nodata: bool) -> None:
    """The original NoData marker and valid elevations remain unchanged."""
    path = tmp_path / "dem.tif"
    values = np.array([[-5, 0], [10, -32768 if has_nodata else 20]], dtype=np.float32)
    _write_raster(path, values)

    expected_mask = values == -32768

    dem, nodata, _, _, mask = read_dem(path)
    assert nodata == -32768
    np.testing.assert_array_equal(dem, values)
    np.testing.assert_array_equal(mask, expected_mask)

    acc, _, _, mask, nodata = load_geotiffs(path)
    assert nodata == -32768
    np.testing.assert_array_equal(acc, values)
    np.testing.assert_array_equal(mask, expected_mask)


def test_validate_filled_nodata(tmp_path: Path) -> None:
    """Accept a filled DEM with a consistent, preserved NoData mask."""
    dem_path = tmp_path / "stitched.tif"
    filled_path = tmp_path / "filled.tif"
    values = np.array([[-5, 0], [10, -32768]], dtype=np.float32)
    _write_raster(dem_path, values)
    _write_raster(filled_path, values)

    _validate_filled_dem(dem_path, filled_path)


def test_reject_inconsistent_filled_nodata(tmp_path: Path) -> None:
    """Reject a masked cell containing a normal elevation rather than NoData."""
    dem_path = tmp_path / "stitched.tif"
    filled_path = tmp_path / "filled.tif"
    values = np.array([[-5, 0], [10, -32768]], dtype=np.float32)
    _write_raster(dem_path, values)
    filled_values = values.copy()
    filled_values[1, 1] = 20
    _write_raster(filled_path, filled_values)

    # Simulate an explicit mask hiding a pixel that contains the wrong value.
    with rasterio.open(filled_path, "r+") as dst:
        dst.write_mask(np.where(values == -32768, 0, 255).astype(np.uint8))

    with pytest.raises(ValueError, match="inconsistent NoData"):
        _validate_filled_dem(dem_path, filled_path)


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
def test_reject_nonfinite_filled_elevations(tmp_path: Path, value: float) -> None:
    """Reject non-finite elevations even if the raster mask is preserved."""
    dem_path = tmp_path / "stitched.tif"
    filled_path = tmp_path / "filled.tif"
    values = np.array([[-5, 0], [10, -32768]], dtype=np.float32)
    _write_raster(dem_path, values)
    values[0, 1] = value
    _write_raster(filled_path, values)

    with pytest.raises(ValueError, match="non-finite elevations"):
        _validate_filled_dem(dem_path, filled_path)
