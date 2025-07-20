import rasterio

from pathlib import Path
from rasterio.merge import merge

from utils import STITCHED_DIR, STITCHED_SUF, FINAL_PADDING
from .ts_helpers import initialise_directories, crop_tiles, merge_tiles
from .df_helpers import final_cleanup


def stitch_tiles(tile_paths: list[Path], new_name: str) -> Path | None:
    """
    Crops padding from a list of GeoTIFF tiles and merges them into a single mosaic.
    """
    print("\nStitcher [INFO]: Starting tile stitcher...\n")
    
    if not tile_paths:
        print("Stitcher [ERROR]: No tiles provided to stitch.")
        return None

    # Create directories and out path
    out_path, temp_crop_dir = initialise_directories(new_name)

    # Use the constant for cropping
    padding_to_crop = FINAL_PADDING

    print(f"Stitching [INFO]: Given {len(tile_paths)} tiles to create {out_path.name}\n")

    try:
        # Crop each tile and save to the temporary directory
        print(f"Stitching [Msg 1/3]: Cropping {padding_to_crop} rows/cols from each side of {len(tile_paths)} tiles...")
        cropped_tiles = crop_tiles(tile_paths, temp_crop_dir, padding_to_crop)

        # Merge the cropped tiles
        print(f"\nStitching [Msg 2/3]: Merging {len(cropped_tiles)} cropped tiles...")
        merge_tiles(cropped_tiles, out_path)
            
        print(f"Stitching [Msg 3/3]: Successfully created stitched file -> {out_path.name}")
        return out_path
    
    except KeyboardInterrupt:
        print("\nStitching [EXITING]: Process interrupted by user. Exiting...\n")
        raise KeyboardInterrupt

    except Exception as e:
        print(f"Stitching [ERROR]: An error occurred during the stitching process.\n   ERROR: {e}")
        return None

    finally:
        final_cleanup()
        print(f"Stitching [DONE]: Finished stitching tiles. Output saved to:\n   - {out_path}\n")



# def stitch_unpadded_tiles(tile_paths: list[Path], new_name: str) -> Path | None:
#     """
#     Merges a list of GeoTIFF tiles into a single mosaic without cropping paddings.
#     """
#     if not tile_paths:
#         print("ERROR: No tiles provided to stitch.")
#         return None

#     # Ensure output directory exists
#     STITCHED_DIR.mkdir(parents=True, exist_ok=True)
#     out_path = STITCHED_DIR / f"{new_name}{STITCHED_SUF}"

#     sources = []
#     try:
#         print(f"\nStitching {len(tile_paths)} tiles to create {out_path.name}...")
#         # Open all input tiles
#         sources = [rasterio.open(path) for path in tile_paths]

#         # Merge into a single mosaic
#         mosaic, out_trans = merge(sources)

#         # Build output metadata from the first tile
#         out_meta = sources[0].meta.copy()
#         out_meta.update({
#             "driver": "GTiff",
#             "height": mosaic.shape[1],
#             "width": mosaic.shape[2],
#             "transform": out_trans,
#         })

#         # Write the merged mosaic
#         with rasterio.open(out_path, "w", **out_meta) as dst:
#             dst.write(mosaic)

#         print(f"Successfully created stitched file: {out_path}")
#         return out_path

#     except Exception as e:
#         print(f"An error occurred during the stitching process: {e}")
#         return None

#     finally:
#         # Close all opened sources
#         for src in sources:
#             try:
#                 src.close()
#             except Exception:
#                 pass
