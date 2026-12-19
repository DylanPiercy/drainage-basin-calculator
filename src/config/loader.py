"""Load TOML and delegate configuration validation to Pydantic."""

import tomllib
from pathlib import Path

from .config import Config


def load_config(path: str | Path = "config.toml") -> Config:
    """Load once, resolving relative paths against the TOML file's directory.

    Loading is read-only. Filesystem availability and work-directory creation
    remain separate operations performed when a dataset is selected.
    Invalid settings raise a Pydantic ValidationError.
    """
    config_file = Path(path).expanduser().resolve()
    try:
        with config_file.open("rb") as file:
            data = tomllib.load(file)
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            f"Configuration not found: {config_file}. Copy config.example.toml to config.toml and edit it."
        ) from exc
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"Invalid TOML in {config_file}: {exc}") from exc

    return Config.model_validate(data, context={"base_dir": config_file.parent})
