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

    dataset_dir: Path
    wbm_dataset_dir: Path
    vrt_dir: Path = Path("data/vrts")
    wbm_dir: Path = Path("data/wbms")
    processing_dir: Path
    output_dir: Path = Path("outputs")

    @field_validator(
        "dataset_dir",
        "wbm_dataset_dir",
        "vrt_dir",
        "wbm_dir",
        "processing_dir",
        "output_dir",
        mode="before",
    )
    @classmethod
    def resolve_path(cls, value: object, info: ValidationInfo) -> Path:
        """Resolve paths relative to the containing TOML file, not the working directory."""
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
            if directory.is_relative_to(self.dataset_dir):
                raise ValueError(f"{name} must not be inside the original COP30 dataset directory.")
        return self

    @property
    def global_vrt(self) -> Path:
        return self.vrt_dir / "COP30_hh.vrt"

    @property
    def tile_link(self) -> Path:
        """Directory referenced by the global VRT's relative source filenames."""
        return self.vrt_dir / "COP30_hh"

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
        if not self.dataset_dir.is_dir():
            raise FileNotFoundError(f"COP30 dataset directory is unavailable: {self.dataset_dir}")
        if not self.global_vrt.is_file():
            raise FileNotFoundError(f"Global VRT not found: {self.global_vrt}")
        if not self.tile_link.is_dir() or not self.tile_link.samefile(self.dataset_dir):
            raise ValueError(f"{self.tile_link} must point to the configured COP30 tile directory: {self.dataset_dir}")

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


class HydrologyConfig(_ConfigModel):
    """Hydrology settings in cells, retaining existing defaults until recalibration."""

    fill_padding_cells: int = Field(default=50, ge=0)
    ocean_threshold_cells: int = Field(default=300, ge=1)
    outlet_threshold_cells: int = Field(default=300, ge=1)
    cluster_radius_cells: int = Field(default=4, ge=0)

    @property
    def dinf_outlet_divisor(self) -> float:
        """Preserve the existing D-Infinity threshold relationship."""
        return self.outlet_threshold_cells / 100


class ProcessingConfig(_ConfigModel):
    """Settings for the forthcoming raster-processing pipeline."""

    workers: int = Field(default=6, ge=1)
    compression: Literal["none", "lzw", "deflate", "zstd"] = "deflate"
    raster_window_mb: int = Field(default=512, ge=1)

    @field_validator("compression", mode="before")
    @classmethod
    def normalise_compression(cls, value: object) -> object:
        return value.lower() if isinstance(value, str) else value


class Config(_ConfigModel):
    """Central configuration shared explicitly by DBC components."""

    paths: PathConfig
    hydrology: HydrologyConfig = Field(default_factory=HydrologyConfig)
    processing: ProcessingConfig = Field(default_factory=ProcessingConfig)

    # Presets are code-defined, not accepted as a user-configurable TOML field.
    datasets: ClassVar[tuple[DatasetConfig, ...]] = PRESET_DATASETS

    def get_dataset(self, key: str) -> DatasetConfig:
        """Resolve a stable dataset key, independently of CLI numbering."""
        for dataset in self.datasets:
            if dataset.key == key:
                return dataset
        raise ValueError(f"Unknown dataset: {key!r}. Available: {', '.join(d.key for d in self.datasets)}")

    def vrt_path(self, key: str) -> Path:
        return self.paths.vrt_dir / self.get_dataset(key).vrt_filename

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
        path = self.vrt_path(key)
        if not path.is_file():
            raise FileNotFoundError(f"Regional VRT not found: {path}")
