from pathlib import Path

from .ts_helpers import initialise_directories, merge_tiles


def stitch_tiles(tile_paths: list[Path], new_name: str) -> Path | None:
    """
    Merges a list of GeoTIFF tiles into a single mosaic.
    """
    print("\n[Stitcher]: Starting tile stitcher...")
    
    if not tile_paths:
        raise ValueError("[Stitcher]: No tiles provided to stitch.")

    # Create directories and out path
    out_path = initialise_directories(new_name)

    try:
        # Merge the tiles
        print(f"[Stitcher]: Merging {len(tile_paths)} tiles...")
        merge_tiles(tile_paths, out_path)
            
        print(f"[Stitcher]: Successfully created stitched file -> {out_path.name}")
        return out_path
    
    except KeyboardInterrupt:
        print("\n[Stitcher] [EXITING]: Process interrupted by user. Exiting...\n")
        raise KeyboardInterrupt

    except Exception as e:
        print(f"[Stitching]: ERROR: An error occurred during the stitching process.\n   ERROR: {e}")
        return None

    finally:
        print(f"[Stitcher]: DONE: Finished stitching tiles. Output saved to:\n   - {out_path}\n")
