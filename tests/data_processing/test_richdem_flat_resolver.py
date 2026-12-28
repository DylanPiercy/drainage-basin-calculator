"""Verify the standalone RichDEM flat resolver and its integration with DBC."""

import os
from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from config import Config, PathConfig, ProcessingConfig, load_config
from data_processing import df_helpers, fill_dem


@pytest.fixture
def config(tmp_path: Path) -> Config:
    """Select the native flat resolver independently of MPI depression filling."""
    return Config(
        paths=PathConfig(
            dem_dataset_dir=tmp_path / "dems",
            wbm_dataset_dir=tmp_path / "wbms",
            processing_dir=tmp_path / "processing",
        ),
        processing=ProcessingConfig(flat_resolver="richdem", workers=2),
    )


@pytest.fixture
def native_config(config: Config) -> Config:
    """Skip native integration tests if the RichDEM executable has not been built."""
    executable = config.paths.richdem_conditioning_executable
    if not executable.is_file() or not os.access(executable, os.X_OK):
        pytest.skip("Build rd_condition_dem.exe and its native dependencies to run native integration tests.")
    return config


def _resolve(tmp_path: Path, values: np.ndarray, config: Config) -> np.ndarray:
    """Exercise the flats-only mode of the combined native executable."""
    source, output = tmp_path / "ungraded.tif", tmp_path / "resolved.tif"
    with rasterio.open(
        source, "w", driver="GTiff", width=values.shape[1], height=values.shape[0],
        count=1, dtype="float64", transform=from_origin(0, 2, 1 / 3600, 1 / 3600),
        crs="EPSG:4326", nodata=-9999,
    ) as raster:
        raster.write(values, 1)
    original = source.read_bytes()
    df_helpers._run_conditioning(source, output, config, mode="flats")
    assert source.read_bytes() == original
    with rasterio.open(output) as raster:
        return raster.read(1)


@pytest.mark.parametrize("height", [-5.0, 0.0, 10.0])
def test_richdem_flat_resolution(tmp_path: Path, native_config: Config, height: float) -> None:
    """Resolve flats at negative, zero and positive elevations, preserving NoData."""
    elevations = np.memmap(tmp_path / "input.dat", mode="w+", dtype=np.float64, shape=(17, 19))
    elevations[:] = height + 20
    elevations[1:-1, 1:-1] = height
    elevations[0, :] = -9999
    elevations[8, 0] = height - 1
    original = elevations.copy()
    resolved = _resolve(tmp_path, elevations, native_config)

    np.testing.assert_array_equal(elevations, original)
    np.testing.assert_array_equal(resolved == -9999, original == -9999)
    assert resolved[8, 0] == height - 1
    assert (resolved[8, 14] - resolved[8, 1]) / 30 > 0
    assert not list(tmp_path.glob("richdem-*"))


def test_richdem_interior_nodata(tmp_path: Path, native_config: Config) -> None:
    """Drain an interior flat towards a NoData hole without altering the mask."""
    elevations = np.memmap(tmp_path / "hole.dat", mode="w+", dtype=np.float64, shape=(31, 31))
    elevations[:] = 20
    elevations[1:-1, 1:-1] = 5
    elevations[15, 15] = -9999
    resolved = _resolve(tmp_path, elevations, native_config)

    assert resolved[15, 15] == -9999
    assert resolved[15, 4] > resolved[15, 14]
    np.testing.assert_array_equal(resolved == -9999, elevations == -9999)


@pytest.fixture
def stitched_dem(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, np.ndarray]:
    """Provide a known filled tile so tests don't depend on MPI."""
    dem_path = tmp_path / "stitched.tif"
    out_path = tmp_path / "filled.tif"
    values = np.full((100, 100), 20, dtype=np.float32)
    values[1:-1, 1:-1] = 0
    values[0, :] = -9999
    values[50, 0] = -1

    with rasterio.open(
        dem_path, "w", driver="GTiff", width=100, height=100, count=1,
        dtype="float32", crs="EPSG:4326", transform=from_origin(0, 2, 1 / 3600, 1 / 3600),
        nodata=-9999,
    ) as dem:
        dem.write(values, 1)
        dem.update_tags(ocean_mask_status="complete")

    def already_filled(source: Path, tile_dir: Path, width: int, height: int, config: Config) -> None:
        assert (width, height) == (1024, 1024)
        (tile_dir / "filled-0_0.tif").write_bytes(source.read_bytes())

    monkeypatch.setattr(df_helpers, "_run_richdem", already_filled)
    return dem_path, out_path, values


@pytest.mark.parametrize("separate_scratch", [False, True])
def test_richdem_flat_pipeline(
    stitched_dem: tuple[Path, Path, np.ndarray], native_config: Config, tmp_path: Path, separate_scratch: bool
) -> None:
    """Exercise native conditioning with the default or an independent scratch root."""
    if separate_scratch:
        native_config = native_config.with_updates(
            paths=native_config.paths.with_updates(richdem_scratch_dir=tmp_path / "ssd")
        )
    dem_path, out_path, values = stitched_dem
    original = dem_path.read_bytes()
    assert fill_dem(dem_path, out_path, config=native_config) == out_path
    with rasterio.open(out_path) as filled:
        assert filled.tags()["flat_resolver"] == "richdem"
        assert filled.tags()["ocean_mask_status"] == "complete"
        assert filled.dtypes == ("float64",)
        assert filled.compression is not None and filled.compression.value == "DEFLATE"
        np.testing.assert_array_equal(filled.read(1) == -9999, values == -9999)
        assert filled.read(1)[50, 80] > filled.read(1)[50, 1]
    assert dem_path.read_bytes() == original
    if separate_scratch:
        assert not list((tmp_path / "ssd").iterdir())


@pytest.mark.parametrize("separate_scratch", [False, True])
def test_failed_richdem_flat_resolution(
    tmp_path: Path, stitched_dem: tuple[Path, Path, np.ndarray], config: Config,
    monkeypatch: pytest.MonkeyPatch, separate_scratch: bool,
) -> None:
    """Verify the scratch location, CLI arguments and atomic failure handling."""
    if separate_scratch:
        config = config.with_updates(paths=config.paths.with_updates(richdem_scratch_dir=tmp_path / "ssd"))
    executable = tmp_path / "rd_condition_dem.exe"
    executable.touch()
    executable.chmod(0o755)
    monkeypatch.setattr(PathConfig, "richdem_conditioning_executable", property(lambda self: executable))

    def failed_run(args, *, cwd, env, config):
        assert args[0] == str(executable)
        assert args[3:5] == ["--mode", "both"]
        assert args[args.index("--zero-increment") + 1] == "1e-12"
        assert args[args.index("--workers") + 1] == "2"
        assert env["OMP_NUM_THREADS"] == "1"
        assert Path(args[1]).is_file()
        assert Path(args[2]).parent == cwd
        scratch = Path(args[args.index("--work-dir") + 1])
        if separate_scratch:
            assert scratch.parent == tmp_path / "ssd"
            assert scratch.is_dir()
            (scratch / "temporary.dat").write_bytes(b"temporary data")
        else:
            assert scratch == cwd
        assert args[args.index("--io-block-size") + 1] == "512"
        assert args[args.index("--log-format") + 1] == "jsonl"
        assert args[args.index("--log-level") + 1] == "debug"
        return -9

    monkeypatch.setattr(df_helpers, "run_conditioning_logged", failed_run)
    dem_path, out_path, _ = stitched_dem
    original = dem_path.read_bytes()
    out_path.write_bytes(b"existing output")
    with pytest.raises(RuntimeError, match="exit code -9"):
        fill_dem(dem_path, out_path, config=config)
    assert dem_path.read_bytes() == original
    assert out_path.read_bytes() == b"existing output"
    assert not list(tmp_path.glob("fill_*"))
    if separate_scratch:
        assert not list((tmp_path / "ssd").iterdir())


def test_richdem_scratch_config(tmp_path: Path) -> None:
    """Resolve relative scratch paths against TOML and protect original datasets."""
    toml = tmp_path / "config.toml"
    base = (
        '[paths]\ndem_dataset_dir = "dems"\nwbm_dataset_dir = "wbms"\n'
        'processing_dir = "processing"\n'
    )
    toml.write_text(base, encoding="utf-8")
    assert load_config(toml).paths.richdem_scratch_dir is None
    toml.write_text(base + 'richdem_scratch_dir = "ssd/scratch"\n', encoding="utf-8")
    assert load_config(toml).paths.richdem_scratch_dir == tmp_path / "ssd/scratch"
    for protected in ("dems/scratch", "wbms/scratch"):
        toml.write_text(base + f'richdem_scratch_dir = "{protected}"\n', encoding="utf-8")
        with pytest.raises(ValueError, match="must not be inside"):
            load_config(toml)


def test_dbc_flat_pipeline(stitched_dem: tuple[Path, Path, np.ndarray], config: Config) -> None:
    """The original disk-backed resolver remains available without the native executable."""
    dem_path, out_path, values = stitched_dem
    config = config.with_updates(processing=ProcessingConfig())
    assert config.processing.flat_resolver == "dbc"
    assert fill_dem(dem_path, out_path, config=config) == out_path
    with rasterio.open(out_path) as filled:
        assert filled.tags()["flat_resolver"] == "dbc"
        np.testing.assert_array_equal(filled.read(1) == -9999, values == -9999)
        assert filled.read(1)[50, 80] > filled.read(1)[50, 1]
