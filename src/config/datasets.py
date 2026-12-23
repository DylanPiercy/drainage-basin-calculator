"""Available Copernicus GLO-30 dataset presets."""

from pydantic import BaseModel, ConfigDict


class DatasetConfig(BaseModel):
    """Definition of a geographic dataset."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid", validate_default=True)

    key: str
    name: str
    vrt_filename: str
    processing_enabled: bool = True


PRESET_DATASETS: tuple[DatasetConfig, ...] = (
    DatasetConfig(
        key="sao_tome_and_principe",
        name="São Tomé and Príncipe",
        vrt_filename="sao_tome_and_principe.vrt",
    ),
    DatasetConfig(
        key="puerto_rico",
        name="Puerto Rico",
        vrt_filename="puerto_rico.vrt",
    ),
    DatasetConfig(
        key="colorado",
        name="Colorado, USA",
        vrt_filename="colorado.vrt",
    ),
    DatasetConfig(
        key="madagascar",
        name="Madagascar",
        vrt_filename="madagascar.vrt",
    ),
    DatasetConfig(
        key="uk_ireland",
        name="United Kingdom and Ireland",
        vrt_filename="uk_ireland.vrt",
    ),
    DatasetConfig(
        key="philippines",
        name="Philippines",
        vrt_filename="philippines.vrt",
    ),
    DatasetConfig(
        key="papua_new_guinea",
        name="Indonesian Papua and Papua New Guinea",
        vrt_filename="papua_new_guinea.vrt",
    ),
    DatasetConfig(
        key="australia",
        name="Australia",
        vrt_filename="australia.vrt",
    ),
    DatasetConfig(
        key="global",
        name="Global",
        vrt_filename="global.vrt",
        processing_enabled=False,
    ),
)
