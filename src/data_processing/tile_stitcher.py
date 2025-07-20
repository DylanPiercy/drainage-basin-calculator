import shutil
import rasterio

from pathlib import Path
from rasterio.merge import merge
from rasterio.windows import Window

from utils import TEMP_DIR, STITCHED_DIR, STITCHED_SUF, FINAL_PADDING


def stitch_tiles(tile_paths: list[Path], new_name: str) -> Path | None:
    """
    Crops padding from a list of GeoTIFF tiles and merges them into a single mosaic.
    """
    if not tile_paths:
        print("ERROR: No tiles provided to stitch.")
        return None
    
    STITCHED_DIR.mkdir(parents=True, exist_ok=True)

    # Define final output path
    out_path = STITCHED_DIR / f"{new_name}{STITCHED_SUF}"

    # Use the constant for cropping
    padding_to_crop = FINAL_PADDING

    # Create a unique temporary directory for this specific stitching job
    temp_crop_dir = TEMP_DIR / f"cropping_{new_name}"
    temp_crop_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"\nStitching {len(tile_paths)} tiles to create {out_path.name}...")
    print(f"Temporary directory for cropped tiles: {temp_crop_dir}")

    cropped_tile_paths = []
    sources_to_mosaic = []
    
    try:
        # Crop each tile and save to the temporary directory
        for tile_path in tile_paths:
            temp_out_path = temp_crop_dir / tile_path.name
            cropped_tile_paths.append(temp_out_path)

            with rasterio.open(tile_path) as src:
                transform = src.transform
                new_transform = rasterio.Affine(
                    transform.a, transform.b,
                    transform.c + (padding_to_crop * transform.a),
                    transform.d, transform.e,
                    transform.f + (padding_to_crop * transform.e)
                )
                
                profile = src.profile.copy()
                profile.update({
                    'height': src.height - 2 * padding_to_crop,
                    'width': src.width - 2 * padding_to_crop,
                    'transform': new_transform
                })

                window = rasterio.windows.Window( # type: ignore
                    padding_to_crop, padding_to_crop,
                    src.width - 2 * padding_to_crop,
                    src.height - 2 * padding_to_crop
                )
                
                cropped_data = src.read(1, window=window)
                with rasterio.open(temp_out_path, 'w', **profile) as dst:
                    dst.write(cropped_data, 1)

        # Merge the cropped tiles
        print(f"\nMerging {len(cropped_tile_paths)} cropped tiles...")
        
        sources_to_mosaic = [rasterio.open(path) for path in cropped_tile_paths]
        mosaic, out_trans = merge(sources_to_mosaic)
        
        out_meta = sources_to_mosaic[0].meta.copy()
        out_meta.update({
            "driver": "GTiff",
            "height": mosaic.shape[1],
            "width": mosaic.shape[2],
            "transform": out_trans,
        })

        with rasterio.open(out_path, "w", **out_meta) as dest:
            dest.write(mosaic)
            
        print(f"Successfully created stitched file: {out_path}")
        return out_path

    except Exception as e:
        print(f"An error occurred during the stitching process: {e}")
        return None

    finally:
        # This block always runs, ensuring files are closed and the temp dir is removed.
        for src in sources_to_mosaic:
            src.close()
        
        if temp_crop_dir.exists():
            print(f"Cleaning up temporary directory: {temp_crop_dir}")
            shutil.rmtree(temp_crop_dir, ignore_errors=True)



def stitch_unpadded_tiles(tile_paths: list[Path], new_name: str) -> Path | None:
    """
    Merges a list of GeoTIFF tiles into a single mosaic without cropping paddings.
    """
    if not tile_paths:
        print("ERROR: No tiles provided to stitch.")
        return None

    # Ensure output directory exists
    STITCHED_DIR.mkdir(parents=True, exist_ok=True)
    out_path = STITCHED_DIR / f"{new_name}{STITCHED_SUF}"

    sources = []
    try:
        print(f"\nStitching {len(tile_paths)} tiles to create {out_path.name}...")
        # Open all input tiles
        sources = [rasterio.open(path) for path in tile_paths]

        # Merge into a single mosaic
        mosaic, out_trans = merge(sources)

        # Build output metadata from the first tile
        out_meta = sources[0].meta.copy()
        out_meta.update({
            "driver": "GTiff",
            "height": mosaic.shape[1],
            "width": mosaic.shape[2],
            "transform": out_trans,
        })

        # Write the merged mosaic
        with rasterio.open(out_path, "w", **out_meta) as dst:
            dst.write(mosaic)

        print(f"Successfully created stitched file: {out_path}")
        return out_path

    except Exception as e:
        print(f"An error occurred during the stitching process: {e}")
        return None

    finally:
        # Close all opened sources
        for src in sources:
            try:
                src.close()
            except Exception:
                pass
