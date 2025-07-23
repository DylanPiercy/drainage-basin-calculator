from pathlib import Path

from utils.constants import FILL_PADDING
from .ts_helpers import initialise_directories, merge_tiles


def stitch_tiles(tile_paths: list[Path], new_name: str) -> Path | None:
    """
    Crops padding from a list of GeoTIFF tiles and merges them into a single mosaic.
    """
    print("\nStitcher [INFO]: Starting tile stitcher...")
    
    if not tile_paths:
        print("Stitcher [ERROR]: No tiles provided to stitch.")
        return None

    # Create directories and out path
    out_path = initialise_directories(new_name)

    try:
        # Merge the cropped tiles
        print(f"Stitching [Msg 1/2]: Merging {len(tile_paths)} tiles...")
        merge_tiles(tile_paths, out_path)
            
        print(f"Stitching [Msg 2/2]: Successfully created stitched file -> {out_path.name}")
        return out_path
    
    except KeyboardInterrupt:
        print("\nStitching [EXITING]: Process interrupted by user. Exiting...\n")
        raise KeyboardInterrupt

    except Exception as e:
        print(f"Stitching [ERROR]: An error occurred during the stitching process.\n   ERROR: {e}")
        return None

    finally:
        print(f"Stitching [DONE]: Finished stitching tiles. Output saved to:\n   - {out_path}\n")
