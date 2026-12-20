"""
Download Copernicus GLO-30 Water Body Masks (WBMs) for DBC.

Supports global and regional downloads, resumable downloads, storage
validation and API rate-limit handling. Regional membership and file sizes
are read from the committed WBM CSV manifest.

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
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import boto3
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
from tqdm import tqdm

# --------------------------------------------------------------------------------------------------
# Dataset and request settings
# --------------------------------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]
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

KEY_PREFIX = "CCM/COP-DEM_GLO-30-DGED/SAR_DGE_30_A4AD/"
TILE_PATTERN = re.compile(r"([NS])(\d{2})_00_([EW])(\d{3})_00")


# --------------------------------------------------------------------------------------------------
# Manifest model
# --------------------------------------------------------------------------------------------------


@dataclass(slots=True)
class MaskTile:
    """One source object, known size and regional memberships."""

    key: str
    size: int | None = None
    regions: tuple[str, ...] = ()

    @property
    def filename(self) -> str:
        return Path(self.key).name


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
        if TILE_PATTERN.search(tile.filename) is None:
            raise ValueError(f"Unrecognised tile filename: {tile.filename}")


def save_manifest(path: Path, tiles: list[MaskTile]) -> None:
    """Persist paths, known sizes and regional memberships atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")

    with temporary.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["key", "bytes", "regions"])
        writer.writerows(
            (tile.key, tile.size if tile.size is not None else "", ";".join(tile.regions)) for tile in tiles
        )

    temporary.replace(path)


def load_manifest(path: Path) -> list[MaskTile]:
    """Load the committed manifest, preserving its regional membership column."""
    if not path.is_file():
        raise FileNotFoundError(f"WBM manifest not found: {path}. Restore the committed CSV before downloading.")

    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != ["key", "bytes", "regions"]:
            raise ValueError("Expected WBM manifest columns: key,bytes,regions. Restore the updated CSV.")

        tiles = [
            MaskTile(
                key=row["key"],
                size=int(row["bytes"]) if row["bytes"] else None,
                regions=tuple(row["regions"].split(";")) if row["regions"] else (),
            )
            for row in reader
        ]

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


def select_tiles(tiles: list[MaskTile], region: str) -> list[MaskTile]:
    """Select all global tiles or those with the requested preset in the CSV."""
    if region == "global":
        return tiles

    selected = [tile for tile in tiles if region in tile.regions]
    if not selected:
        raise ValueError(f"No WBM tiles listed for region: {region}")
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

    # Import DBC's configuration from the source directory.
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

    print(f"COP30 WBM {RELEASE} — {dataset.name}")
    manifest = args.manifest.expanduser().resolve() if args.manifest else config.paths.wbm_dir / MANIFEST_FILENAME
    tiles = load_manifest(manifest)
    selected = select_tiles(tiles, dataset.key)
    destination.mkdir(exist_ok=True)
    download_tiles(tiles, selected, destination, manifest, args.profile)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt as exc:
        print("\nStopped. Run again to resume.")
        raise SystemExit(130) from exc
    except Exception as exc:
        print(f"Download failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
