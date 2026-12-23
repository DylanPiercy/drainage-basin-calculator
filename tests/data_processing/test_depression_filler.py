"""Verify regional depression filling and failure handling."""

from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

import data_processing.depression_filler as depression_filler
from config import Config, PathConfig
from data_processing import fill_dem


@pytest.fixture
def stitched_dem(tmp_path: Path) -> tuple[Config, Path, Path]:
    """Create a small ocean-masked DEM with an interior depression."""
    config = Config(
        paths=PathConfig(
            dem_dataset_dir=tmp_path / "dems",
            wbm_dataset_dir=tmp_path / "wbms",
            processing_dir=tmp_path / "processing",
        )
    )
    dem_path = config.stitched_dem_path("uk_ireland")
    out_path = config.filled_dem_path("uk_ireland")
    dem_path.parent.mkdir(parents=True)
    out_path.parent.mkdir(parents=True)

    values = np.tile(np.arange(14, 7, -1, dtype=np.float32)[:, None], (1, 7))
    values[0, :] = -9999
    values[3, 3] = 0

    with rasterio.open(
        dem_path,
        "w",
        driver="GTiff",
        width=7,
        height=7,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=from_origin(0, 2, 1 / 3600, 1 / 3600),
        nodata=-9999,
    ) as dem:
        dem.write(values, 1)
        dem.update_tags(ocean_mask_status="complete")

    return config, dem_path, out_path


def test_fill_dem(stitched_dem: tuple[Config, Path, Path]) -> None:
    """Run WhiteboxTools and preserve the original stitched DEM and ocean mask."""
    config, dem_path, out_path = stitched_dem
    original = dem_path.read_bytes()

    assert fill_dem(dem_path, out_path, config=config) == out_path

    with rasterio.open(out_path) as filled:
        assert filled.read(1)[3, 3] >= 10
        assert not filled.read_masks(1)[0].any()

    assert dem_path.read_bytes() == original


def test_failed_fill_preserves_files(
    stitched_dem: tuple[Config, Path, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed write cannot replace an existing filled DEM or damage the input."""
    config, dem_path, out_path = stitched_dem
    original = dem_path.read_bytes()
    out_path.write_bytes(b"existing output")

    def failed_fill(_wbt: object, _dem: Path, output: Path) -> None:
        output.write_bytes(b"incomplete output")
        raise RuntimeError("Synthetic filling failure")

    monkeypatch.setattr(depression_filler, "init_wbt", lambda _config: object())
    monkeypatch.setattr(depression_filler, "wbt_fill", failed_fill)

    with pytest.raises(RuntimeError, match="Synthetic filling failure"):
        fill_dem(dem_path, out_path, config=config)

    assert dem_path.read_bytes() == original
    assert out_path.read_bytes() == b"existing output"
    assert not list(out_path.parent.glob("fill_*"))


def test_reject_unmasked_dem(stitched_dem: tuple[Config, Path, Path]) -> None:
    """Reject a DEM that has not completed ocean masking."""
    config, dem_path, out_path = stitched_dem
    with rasterio.open(dem_path, "r+") as dem:
        dem.update_tags(ocean_mask_status="processing")

    with pytest.raises(ValueError, match="Ocean masking must be completed"):
        fill_dem(dem_path, out_path, config=config)

    assert not out_path.exists()
