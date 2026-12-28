"""Immutable configuration models and derived paths."""

from pathlib import Path
from typing import Any, ClassVar, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

from .datasets import PRESET_DATASETS, DatasetConfig


class _ConfigModel(BaseModel):
    """Base model providing shared configuration behaviour."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
        validate_default=True,
        revalidate_instances="always",
    )

    def __new__(cls, *args: Any, **kwargs: Any) -> Self:
        """Prevent direct instantiation of the base model."""
        if cls is _ConfigModel:
            raise TypeError("_ConfigModel cannot be instantiated directly.")

        return super().__new__(cls)

    # REVIEW: Is this needed - will we ever update the config at runtine?
    def with_updates(self, **changes: Any) -> Self:
        """Return a new configuration instance with validated changes."""
        values = self.model_dump(round_trip=True) | changes
        return type(self).model_validate(values)


class PathConfig(_ConfigModel):
    """User-configurable roots and derived directories."""

    dem_dataset_dir: Path
    wbm_dataset_dir: Path
    dem_dir: Path = Path("data/dems")
    wbm_dir: Path = Path("data/wbms")
    processing_dir: Path
    richdem_scratch_dir: Path | None = None
    output_dir: Path = Path("outputs")
    richdem_log_dir: Path = Path("logs")

    @field_validator(
        "dem_dataset_dir",
        "wbm_dataset_dir",
        "dem_dir",
        "wbm_dir",
        "processing_dir",
        "richdem_scratch_dir",
        "richdem_log_dir",
        "output_dir",
        mode="before",
    )
    @classmethod
    def resolve_path(cls, value: object, info: ValidationInfo) -> Path | None:
        """Resolve paths relative to the containing TOML file, not the working directory."""
        if value is None and info.field_name == "richdem_scratch_dir":
            return None
        if isinstance(value, str):
            if not value.strip():
                raise ValueError("Path value must not be empty.")
            path = Path(value)
        elif isinstance(value, Path):
            path = value
        else:
            raise ValueError("Expected a path string or Path.")

        path = path.expanduser()
        if not path.is_absolute():
            context = info.context
            base = context["base_dir"] if isinstance(context, dict) and "base_dir" in context else Path.cwd()
            path = base / path
        return path.resolve()

    @model_validator(mode="after")
    def protect_source_directory(self) -> Self:
        """Prevent generated files from being stored inside the original dataset."""
        for name, directory in (
            ("wbm_dataset_dir", self.wbm_dataset_dir),
            ("wbm_dir", self.wbm_dir),
            ("processing_dir", self.processing_dir),
            ("output_dir", self.output_dir),
        ):
            if directory.is_relative_to(self.dem_dataset_dir):
                raise ValueError(f"{name} must not be inside the original COP30 dataset directory.")
        if any(self.richdem_log_dir.is_relative_to(source) for source in (self.dem_dataset_dir, self.wbm_dataset_dir)):
            raise ValueError("richdem_log_dir must not be inside the original DEM or WBM dataset directory.")
        scratch = self.richdem_scratch_dir
        if scratch is not None and (
            scratch.is_relative_to(self.dem_dataset_dir) or scratch.is_relative_to(self.wbm_dataset_dir)
        ):
            raise ValueError("richdem_scratch_dir must not be inside the original DEM or WBM dataset directory.")
        return self

    @property
    def richdem_executable(self) -> Path:
        """Locate the compiled RichDEM executable in the repository submodule."""
        root = Path(__file__).resolve().parents[2]
        return root / "external/richdem/build/programs/parallel_priority_flood/parallel_pf.exe"

    @property
    def richdem_conditioning_executable(self) -> Path:
        """Locate the combined RichDEM conditioning executable in the submodule."""
        return self.richdem_executable.parents[2] / "apps" / "rd_condition_dem.exe"

    @property
    def global_dem_vrt(self) -> Path:
        return self.dem_dir / "global.vrt"

    @property
    def dem_tile_link(self) -> Path:
        """Directory referenced by the global VRT's relative source filenames."""
        return self.dem_dir / "COP30_hh"

    @property
    def global_wbm_vrt(self) -> Path:
        return self.wbm_dir / "global.vrt"

    @property
    def wbm_tile_link(self) -> Path:
        """Directory referenced by the global WBM VRT's relative source filenames."""
        return self.wbm_dir / "COP30_wbm"

    @property
    def dem_manifest_path(self) -> Path:
        """Location reserved for the future DEM download manifest."""
        return self.dem_dir / "cop30_hh.csv"

    @property
    def wbm_manifest_path(self) -> Path:
        """Manifest containing WBM object keys, byte sizes and regional membership."""
        return self.wbm_dir / "cop30_wbm_2024_1.csv"

    @property
    def stitched_dir(self) -> Path:
        return self.processing_dir / "stitched"

    @property
    def filled_dir(self) -> Path:
        return self.processing_dir / "filled"

    @property
    def temp_dir(self) -> Path:
        return self.processing_dir / "temp"

    @property
    def d8_direction_dir(self) -> Path:
        return self.output_dir / "d8_direction"

    @property
    def d8_accumulation_dir(self) -> Path:
        return self.output_dir / "d8_accumulation"

    @property
    def dinf_direction_dir(self) -> Path:
        return self.output_dir / "dinf_direction"

    @property
    def dinf_accumulation_dir(self) -> Path:
        return self.output_dir / "dinf_accumulation"

    @property
    def basins_dir(self) -> Path:
        return self.output_dir / "geojson_basins"

    @property
    def maps_dir(self) -> Path:
        return self.output_dir / "maps"

    def validate_source_layout(self) -> None:
        """Check local source paths without modifying them or reading terrain pixels."""
        self._validate_dem_layout()
        self._validate_wbm_layout()

    def _validate_dem_layout(self) -> None:
        """Check the DEM source directory, global VRT and relative tile link."""
        if not self.dem_dataset_dir.is_dir():
            raise FileNotFoundError(f"COP30 dataset directory is unavailable: {self.dem_dataset_dir}")
        if not self.global_dem_vrt.is_file():
            raise FileNotFoundError(f"Global VRT not found: {self.global_dem_vrt}")
        if not self.dem_tile_link.is_dir() or not self.dem_tile_link.samefile(self.dem_dataset_dir):
            raise ValueError(
                f"{self.dem_tile_link} must point to the configured COP30 tile directory: {self.dem_dataset_dir}"
            )

    def _validate_wbm_layout(self) -> None:
        """Check the WBM source directory, global VRT and relative tile link."""
        if not self.wbm_dataset_dir.is_dir():
            raise FileNotFoundError(f"COP30 WBM dataset directory is unavailable: {self.wbm_dataset_dir}")
        if not self.global_wbm_vrt.is_file():
            raise FileNotFoundError(f"Global WBM VRT not found: {self.global_wbm_vrt}")
        if not self.wbm_tile_link.is_dir() or not self.wbm_tile_link.samefile(self.wbm_dataset_dir):
            raise ValueError(
                f"{self.wbm_tile_link} must point to the configured COP30 WBM tile directory: {self.wbm_dataset_dir}"
            )

    def create_work_directories(self) -> None:
        """Create writable processing/output directories, after checking source availability."""
        self.validate_source_layout()
        for path in (
            self.stitched_dir,
            self.filled_dir,
            self.temp_dir,
            self.d8_direction_dir,
            self.d8_accumulation_dir,
            self.dinf_direction_dir,
            self.dinf_accumulation_dir,
            self.basins_dir,
            self.maps_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)

        if self.richdem_scratch_dir is not None:
            self.richdem_scratch_dir.mkdir(parents=True, exist_ok=True)


class HydrologyConfig(_ConfigModel):
    """Hydrology settings calibrated for COP30 resolution."""

    outlet_threshold_cells: int = Field(default=2700, ge=1)
    dinf_outlet_threshold_cells: int = Field(default=900, ge=1)
    cluster_radius_cells: int = Field(default=12, ge=0)

    @property
    def dinf_outlet_divisor(self) -> float:
        return self.outlet_threshold_cells / self.dinf_outlet_threshold_cells


class ProcessingConfig(_ConfigModel):
    """Settings for the forthcoming raster-processing pipeline."""

    workers: int = Field(default=6, ge=1)
    compression: Literal["none", "lzw", "deflate", "zstd"] = "deflate"
    raster_window_mb: int = Field(default=512, ge=1)
    richdem_tile_size: int = Field(default=1024, ge=300, le=4096)
    richdem_io_block_size: int = Field(default=512, ge=16, le=2048)
    richdem_log_level: Literal["debug", "info", "warning", "error"] = "info"
    richdem_progress: bool = True
    flat_resolver: Literal["dbc", "richdem"] = "dbc"

    @field_validator("compression", mode="before")
    @classmethod
    def normalise_compression(cls, value: object) -> object:
        return value.lower() if isinstance(value, str) else value


class MappingConfig(_ConfigModel):
    """Settings for the generated HTML map previews."""

    max_raster_dimension: int = Field(default=4096, ge=1)


class Config(_ConfigModel):
    """Central configuration shared explicitly by DBC components."""

    paths: PathConfig
    hydrology: HydrologyConfig = Field(default_factory=HydrologyConfig)
    processing: ProcessingConfig = Field(default_factory=ProcessingConfig)
    mapping: MappingConfig = Field(default_factory=MappingConfig)

    # Presets are code-defined, not accepted as a user-configurable TOML field.
    datasets: ClassVar[tuple[DatasetConfig, ...]] = PRESET_DATASETS

    def get_dataset(self, key: str) -> DatasetConfig:
        """Resolve a stable dataset key, independently of CLI numbering."""
        for dataset in self.datasets:
            if dataset.key == key:
                return dataset
        raise ValueError(f"Unknown dataset: {key!r}. Available: {', '.join(d.key for d in self.datasets)}")

    def dem_vrt_path(self, key: str) -> Path:
        """Resolve the DEM VRT for the selected dataset preset."""
        return self.paths.dem_dir / self.get_dataset(key).vrt_filename

    def wbm_vrt_path(self, key: str) -> Path:
        """Resolve the WBM VRT for the selected dataset preset."""
        return self.paths.wbm_dir / self.get_dataset(key).vrt_filename

    def stitched_dem_path(self, key: str) -> Path:
        return self.paths.stitched_dir / f"{self.get_dataset(key).key}_stitched.tif"

    def filled_dem_path(self, key: str) -> Path:
        return self.paths.filled_dir / f"{self.get_dataset(key).key}_stitched_filled.tif"

    def dataset_temp_dir(self, key: str) -> Path:
        return self.paths.temp_dir / self.get_dataset(key).key

    def validate_dataset(self, key: str) -> None:
        """Check whether a selected preset is available for regional processing."""
        dataset = self.get_dataset(key)
        if not dataset.processing_enabled:
            raise ValueError(f"Processing dataset {dataset.name!r} is not supported yet.")
        self.paths.validate_source_layout()
        path = self.dem_vrt_path(key)
        if not path.is_file():
            raise FileNotFoundError(f"Regional VRT not found: {path}")

        wbm_path = self.wbm_vrt_path(key)
        if not wbm_path.is_file():
            raise FileNotFoundError(f"Regional WBM VRT not found: {wbm_path}")
