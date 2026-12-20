"""
Download Copernicus GLO-30 Water Body Masks (WBMs) for DBC.

Supports global and regional downloads, resumable downloads, storage
validation, API rate-limit handling, and automatic manifest generation.

Download and manifest directories are defined in config.toml.
Authentication uses the configured AWS credentials profile.

Usage (from the project root):

    # Download the global dataset
    uv run scripts/download_cop30_wbm.py

    # Download a specific regional dataset
    uv run scripts/download_cop30_wbm.py --region uk_ireland

    # Use an alternative AWS credentials profile
    uv run scripts/download_cop30_wbm.py --profile copernicus

    # Display all available command-line arguments
    uv run scripts/download_cop30_wbm.py --help
"""

import argparse
import csv
import re
import shutil
import sys
import time
import xml.etree.ElementTree as ET
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import boto3
import requests
from botocore.config import Config as S3Config
from botocore.exceptions import (
    ClientError,
    ConnectionClosedError,
    ConnectTimeoutError,
    EndpointConnectionError,
    IncompleteReadError,
    ReadTimeoutError,
    ResponseStreamingError,
)
from shapely import box, from_wkt, prepare
from shapely.affinity import affine_transform
from tqdm import tqdm

# --------------------------------------------------------------------------------------------------
# Dataset and request settings
# --------------------------------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
ENDPOINT = "https://eodata.dataspace.copernicus.eu/"
RELEASE = "2024_1"
EXPECTED_COUNT = 26_475
REQUEST_INTERVAL = 0.25
MAX_ATTEMPTS = 6

MANIFEST_FILENAME = f"cop30_wbm_{RELEASE}.csv"
LEGACY_INVENTORY = Path.home() / f"cop30_wbm_{RELEASE}.csv"

# This is an estimate for unknown sizes, rather than a guaranteed file size.
DEFAULT_ESTIMATED_BYTES = 1_000_000
ESTIMATE_MARGIN = 1.25
DISK_RESERVE_BYTES = 64 * 1024**2

FILTER = (
    "Collection/Name eq 'CCM' and "
    "Attributes/OData.CSC.StringAttribute/any("
    "att:att/Name eq 'dataset' and "
    f"att/OData.CSC.StringAttribute/Value eq 'COP-DEM_GLO-30-DGED/{RELEASE}')"
)
KEY_PREFIX = "CCM/COP-DEM_GLO-30-DGED/SAR_DGE_30_A4AD/"
TILE_PATTERN = re.compile(r"([NS])(\d{2})_00_([EW])(\d{3})_00")


# --------------------------------------------------------------------------------------------------
# Manifest model and catalogue
# --------------------------------------------------------------------------------------------------


@dataclass(slots=True)
class MaskTile:
    """One source object and its known size, if available."""

    key: str
    size: int | None = None

    @property
    def filename(self) -> str:
        return Path(self.key).name

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        """Return the native one-degree tile bounds in WGS84."""
        match = TILE_PATTERN.search(self.filename)
        if match is None:
            raise ValueError(f"Unrecognised tile filename: {self.filename}")

        hemisphere, latitude, meridian, longitude = match.groups()
        south = int(latitude) * (-1 if hemisphere == "S" else 1)
        west = int(longitude) * (-1 if meridian == "W" else 1)
        return west, south, west + 1, south + 1


def fetch_catalogue() -> list[MaskTile]:
    """Retrieve one release of global WBM object paths, without raster data."""
    keys: set[str] = set()

    with requests.Session() as session, tqdm(total=7, desc="Catalogue", unit="year") as progress:
        for year in (2010, 2011, 2012, 2013, 2014, 2019, 2020):
            for month in range(1, 13):
                next_year = year + (month == 12)
                next_month = month % 12 + 1
                params = {
                    "$filter": (
                        f"{FILTER} and "
                        f"ContentDate/Start ge {year}-{month:02d}-01T00:00:00.000Z and "
                        f"ContentDate/Start lt {next_year}-{next_month:02d}-01T00:00:00.000Z"
                    ),
                    "$expand": "Attributes",
                    "$top": 1000,
                }

                url = CATALOGUE
                while url:
                    response = session.get(url, params=params, timeout=120)
                    response.raise_for_status()
                    data = response.json()

                    for product in data["value"]:
                        attrs = {a["Name"]: a["Value"] for a in product["Attributes"]}
                        tile = attrs["eopIdentifier"].split(":")[-2]
                        path = product["S3Path"].removeprefix("/eodata/").rstrip("/")
                        keys.add(f"{path}/{tile}/AUXFILES/{tile}_WBM.tif")

                    url = data.get("@odata.nextLink")
                    params = None

            progress.update(1)

    if len(keys) != EXPECTED_COUNT:
        raise RuntimeError(f"Expected {EXPECTED_COUNT:,} WBMs, found {len(keys):,}.")

    return [MaskTile(key) for key in sorted(keys)]


def validate_manifest(tiles: list[MaskTile]) -> None:
    """Reject incomplete inventories, duplicate names and invalid object paths."""
    if len(tiles) != EXPECTED_COUNT or len({tile.key for tile in tiles}) != EXPECTED_COUNT:
        raise ValueError(f"Expected {EXPECTED_COUNT:,} unique WBM paths, found {len(tiles):,}.")

    if len({tile.filename for tile in tiles}) != EXPECTED_COUNT:
        raise ValueError("Manifest contains duplicate WBM filenames.")

    for tile in tiles:
        if not tile.key.startswith(KEY_PREFIX) or not tile.filename.endswith("_WBM.tif"):
            raise ValueError(f"Invalid WBM object path: {tile.key}")
        if tile.size is not None and tile.size <= 0:
            raise ValueError(f"Invalid WBM file size: {tile.key}")
        _ = tile.bounds  # Validate the coordinate-bearing filename.


def save_manifest(path: Path, tiles: list[MaskTile]) -> None:
    """Persist paths and known sizes atomically so subsequent runs can resume."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")

    with temporary.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["key", "bytes"])
        writer.writerows((tile.key, tile.size if tile.size is not None else "") for tile in tiles)

    temporary.replace(path)


def load_manifest(path: Path) -> list[MaskTile]:
    """Load the reusable manifest or generate it on the first run."""
    if path.is_file():
        with path.open(newline="", encoding="utf-8") as file:
            tiles = [MaskTile(row["key"], int(row["bytes"]) if row["bytes"] else None) for row in csv.DictReader(file)]
    else:
        tiles = fetch_catalogue()

    validate_manifest(tiles)

    # Recover the successful HEAD requests from the earlier inventory script.
    if LEGACY_INVENTORY.is_file() and LEGACY_INVENTORY.resolve() != path.resolve():
        known = {}
        with LEGACY_INVENTORY.open(newline="", encoding="utf-8") as file:
            for row in csv.DictReader(file):
                try:
                    size = int(row["bytes"])
                    if size > 0:
                        known[row["key"]] = size
                except KeyError, TypeError, ValueError:
                    continue
        for tile in tiles:
            if tile.size is None:
                tile.size = known.get(tile.key)

    save_manifest(path, tiles)
    return tiles


# --------------------------------------------------------------------------------------------------
# Region selection and disk space
# --------------------------------------------------------------------------------------------------


def select_tiles(tiles: list[MaskTile], vrt: Path | None) -> list[MaskTile]:
    """Select native tiles intersecting the exact cutline of a DBC regional VRT."""
    if vrt is None:
        return tiles

    root = ET.parse(vrt).getroot()
    cutline = root.findtext(".//GDALWarpOptions/Cutline")
    source_transform = root.findtext(".//GenImgProjTransformer/SrcGeoTransform")
    if not cutline or not source_transform:
        raise ValueError(f"Expected a DBC warped regional VRT with a polygon cutline: {vrt}")

    # GDAL stores the cutline in source raster pixel coordinates.
    # Convert into WGS84 using the source affine transform, not the destination grid.
    x, a, b, y, d, e = map(float, source_transform.split(","))
    region = affine_transform(from_wkt(cutline), [a, b, d, e, x, y])
    if region.is_empty or not region.is_valid:
        raise ValueError(f"Invalid regional cutline: {vrt}")
    prepare(region)

    selected = [tile for tile in tiles if region.intersects(box(*tile.bounds))]
    if not selected:
        raise ValueError(f"No WBM tiles intersect the regional VRT: {vrt}")
    return selected


def check_existing(tile: MaskTile, destination: Path) -> bool:
    """Reuse complete local files, recording their sizes if previously unknown."""
    if not destination.exists() and not destination.is_symlink():
        return False
    if destination.is_symlink() or not destination.is_file():
        raise ValueError(f"Unexpected destination: {destination}")

    size = destination.stat().st_size
    if size <= 0 or (tile.size is not None and size != tile.size):
        raise ValueError(f"Existing file has an unexpected size: {destination}")

    # Previous downloader writes complete files atomically and uses .part for incomplete files.
    tile.size = size
    return True


def require_space(destination: Path, required: int) -> None:
    """Ensure there is enough free space, retaining a small operating reserve."""
    free = shutil.disk_usage(destination).free
    if required > 0 and free < required + DISK_RESERVE_BYTES:
        raise OSError(
            f"Insufficient disk space: {free / 1e9:.2f} GB free; "
            f"{(required + DISK_RESERVE_BYTES) / 1e9:.2f} GB required."
        )


def check_download_space(all_tiles: list[MaskTile], pending: list[MaskTile], destination: Path) -> tuple[int, bool]:
    """Check exact known sizes or a conservative estimate for unknown tiles."""
    known = [tile.size for tile in all_tiles if tile.size is not None]
    mean_size = sum(known) / len(known) if known else DEFAULT_ESTIMATED_BYTES
    estimated_size = int(mean_size * ESTIMATE_MARGIN)
    estimate = any(tile.size is None for tile in pending)
    required = sum(tile.size if tile.size is not None else estimated_size for tile in pending)
    # Allow extra room for filesystem allocation and metadata per file.
    require_space(destination, required + 4096 * len(pending))
    return required, estimate


# --------------------------------------------------------------------------------------------------
# Downloads and retry handling
# --------------------------------------------------------------------------------------------------


def retry_delay(exc: ClientError, attempt: int) -> int | None:
    """Determine retry delay for transient HTTP errors, honouring Retry-After."""
    metadata = exc.response.get("ResponseMetadata", {})
    status = metadata.get("HTTPStatusCode")
    code = exc.response.get("Error", {}).get("Code")
    limited = status == 429 or code in ("429", "TooManyRequests")
    if not limited and status not in (500, 502, 503, 504):
        return None

    retry_after = metadata.get("HTTPHeaders", {}).get("retry-after", "")
    return max((60 if limited else 5) * 2**attempt, int(retry_after) if retry_after.isdigit() else 0)


def download_tile(s3, tile: MaskTile, destination: Path) -> None:
    """Download and verify an individual mask; never write a partial final file."""
    partial = destination.with_suffix(".tif.part")
    if partial.is_symlink():
        raise ValueError(f"Unexpected symbolic link: {partial}")

    for attempt in range(MAX_ATTEMPTS):
        time.sleep(REQUEST_INTERVAL)
        try:
            response = s3.get_object(Bucket="eodata", Key=tile.key)
            with closing(response["Body"]) as body:
                expected = int(response["ContentLength"])
                if expected <= 0 or (tile.size is not None and tile.size != expected):
                    raise ValueError(f"Unexpected remote file size: {tile.key}")

                # ContentLength is available before the body is written; no extra HEAD needed.
                require_space(destination.parent, expected + 4096)
                with partial.open("wb") as file:
                    for chunk in body.iter_chunks(chunk_size=1024 * 1024):
                        file.write(chunk)

            actual = partial.stat().st_size
            if actual != expected:
                raise IncompleteReadError(actual_bytes=actual, expected_bytes=expected)

            partial.replace(destination)
            tile.size = actual
            return

        except ClientError as exc:
            delay = retry_delay(exc, attempt)
            if delay is None or attempt == MAX_ATTEMPTS - 1:
                raise
            tqdm.write(f"Server busy; retrying in {delay}s.")
            time.sleep(delay)

        except (
            ConnectTimeoutError,
            ConnectionClosedError,
            EndpointConnectionError,
            ReadTimeoutError,
            ResponseStreamingError,
            IncompleteReadError,
        ):
            if attempt == MAX_ATTEMPTS - 1:
                raise
            delay = 5 * 2**attempt
            tqdm.write(f"Connection interrupted; retrying in {delay}s.")
            time.sleep(delay)

        finally:
            partial.unlink(missing_ok=True)


def download_tiles(
    tiles: list[MaskTile], selected: list[MaskTile], destination: Path, manifest: Path, profile: str
) -> None:
    """Resume an incomplete download, update the manifest and print a final summary."""
    pending = [tile for tile in selected if not check_existing(tile, destination / tile.filename)]
    existing = len(selected) - len(pending)
    remaining_bytes, estimated = check_download_space(tiles, pending, destination)
    save_manifest(manifest, tiles)

    print(f"Destination: {destination}")
    print(f"Files: {len(selected):,} total | {existing:,} existing | {len(pending):,} remaining")
    print(f"Required: {remaining_bytes / 1e9:.2f} GB ({'estimated' if estimated else 'known sizes'})")
    print(f"Available: {shutil.disk_usage(destination).free / 1e9:.2f} GB")

    if pending:
        s3 = boto3.Session(profile_name=profile).client(
            "s3",
            endpoint_url=ENDPOINT,
            config=S3Config(retries={"mode": "standard", "total_max_attempts": 1}),
        )
        downloaded = 0
        try:
            with tqdm(total=len(selected), initial=existing, desc="WBM", unit="file") as progress:
                for tile in pending:
                    download_tile(s3, tile, destination / tile.filename)
                    downloaded += 1
                    progress.update(1)
                    if downloaded % 100 == 0:
                        save_manifest(manifest, tiles)
        finally:
            save_manifest(manifest, tiles)

    total_size = sum(tile.size or 0 for tile in selected)
    print(f"Complete: {len(selected):,} files | {total_size / 1e9:.2f} GB")
    print(f"Manifest: {manifest}")


# --------------------------------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=PROJECT_ROOT / "config.toml")
    parser.add_argument("--region", default="global", help="DBC dataset preset key (default: global).")
    parser.add_argument("--destination", type=Path, help="Override the configured WBM dataset directory.")
    parser.add_argument("--profile", default="copernicus", help="AWS credentials profile.")
    parser.add_argument("--manifest", type=Path, help="Override the manifest path in the configured WBM directory.")
    args = parser.parse_args()

    # Standalone UV scripts have their own environment. Import DBC's actual configuration
    # implementation from its source directory, rather than duplicating TOML parsing.
    sys.path.insert(0, str(PROJECT_ROOT / "src"))
    from config import load_config

    config = load_config(args.config)
    dataset = config.get_dataset(args.region)
    source = config.paths.dataset_dir
    if not source.is_dir() or not any(source.rglob("*.tif")):
        raise FileNotFoundError(f"Configured DEM tiles unavailable: {source}")

    destination = args.destination.expanduser().resolve() if args.destination else config.paths.wbm_dataset_dir
    if destination.is_relative_to(source):
        raise ValueError("The WBM destination must not be inside the DEM directory.")
    if not destination.parent.is_dir():
        raise FileNotFoundError(f"WBM destination parent is unavailable: {destination.parent}")
    if destination.is_symlink():
        raise ValueError(f"WBM destination must not be a symbolic link: {destination}")

    vrt = config.vrt_path(dataset.key) if dataset.key != "global" else None
    if vrt is not None and not vrt.is_file():
        raise FileNotFoundError(f"Regional VRT unavailable: {vrt}")

    print(f"COP30 WBM {RELEASE} — {dataset.name}")
    manifest = args.manifest.expanduser().resolve() if args.manifest else config.paths.wbm_dir / MANIFEST_FILENAME
    tiles = load_manifest(manifest)
    selected = select_tiles(tiles, vrt)
    destination.mkdir(exist_ok=True)
    download_tiles(tiles, selected, destination, manifest, args.profile)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped. Run again to resume.")
        raise SystemExit(130)
    except Exception as exc:
        print(f"Download failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
