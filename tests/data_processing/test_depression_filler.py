"""Verify regional depression filling and failure handling."""

from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

import data_processing.depression_filler as depression_filler
from config import Config, PathConfig, ProcessingConfig
from data_processing import fill_dem
from data_processing.flat_resolver import resolve_flats


@pytest.fixture
def stitched_dem(tmp_path: Path) -> tuple[Config, Path, Path]:
    """Create a small ocean-masked DEM with an interior depression."""
    config = Config(
        paths=PathConfig(
            dem_dataset_dir=tmp_path / "dems",
            wbm_dataset_dir=tmp_path / "wbms",
            processing_dir=tmp_path / "processing",
        ),
        processing=ProcessingConfig(workers=1, richdem_tile_size=300),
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
    """Run RichDEM and preserve the original stitched DEM and ocean mask."""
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

    def failed_fill(_dem: Path, output: Path, *, config: Config) -> None:
        output.write_bytes(b"incomplete output")
        raise RuntimeError("Synthetic filling failure")

    monkeypatch.setattr(depression_filler, "richdem_fill", failed_fill)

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


def test_flat_resolution(tmp_path: Path) -> None:
    """Resolve a zero-elevation flat towards a negative outlet, preserving NoData."""
    shape = (7, 9)
    elevations = np.memmap(tmp_path / "flat.dat", mode="w+", dtype=np.float64, shape=shape)
    elevations[:] = 10
    elevations[1:-1, 1:-1] = 0
    elevations[3, 0] = -1
    elevations[0, :] = -9999
    resolved = resolve_flats(elevations, -9999, tmp_path)
    assert resolved[3, 1] == 0
    assert resolved[3, 2] > resolved[3, 1]
    assert resolved[3, 6] > resolved[3, 2]
    assert np.array_equal(resolved == -9999, elevations == -9999)
    assert resolved[3, 0] == -1
    assert resolved[3, 8] == 10


def test_cross_tile_fill(stitched_dem: tuple[Config, Path, Path]) -> None:
    """Fill a depression crossing tile edges and preserve an interior NoData hole."""
    config, dem_path, out_path = stitched_dem
    size = 650
    values = np.full((size, size), 20, dtype=np.float32)
    values[200:450, 200:450] = 0
    values[325, :200] = 5
    values[100, 100] = -9999
    values[100, 101] = -5
    with rasterio.open(
        dem_path,
        "w",
        driver="GTiff",
        width=size,
        height=size,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=from_origin(0, 2, 1 / 3600, 1 / 3600),
        nodata=-9999,
    ) as dem:
        dem.write(values, 1)
        dem.update_tags(ocean_mask_status="complete")
    fill_dem(dem_path, out_path, config=config)
    with rasterio.open(out_path) as filled:
        result = filled.read(1)
        assert result[325, 325] >= 5
        assert result[325, 325] < 5.000001
        assert result[325, 325] > result[325, 200]
        assert result[100, 100] == -9999
        assert result[100, 101] == -5
