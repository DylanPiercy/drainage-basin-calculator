"""Entry point for the Drainage Basin Calculator."""

import sys
import time
from pathlib import Path
from typing import Literal

from cli import print_begin, reprocess_data, select_algorithm, select_dataset
from config import load_config
from dbc import calculate_land_statistics, prepare_dem, run_d_algorithm

# Line break
LB = (
    "\n==============================================================================================================="
)


def main() -> int:
    """Load configuration and run the selected drainage basin workflow."""
    start_time = None
    print(f"{LB}\n\n[DBC]: Drainage Basin Calculator initialising...\n")

    try:
        # Load the config
        config = load_config()

        # Print the welcome message
        print_begin()
        print(LB)

        dataset_key: str = select_dataset(config)
        config.validate_dataset(key=dataset_key)

        algorithm: Literal["d8", "dinf"] = select_algorithm()

        # Create the working directories specified in the configuration.
        config.paths.create_work_directories()

        # Let the user decide whether to reuse an existing regional DEM.
        processed_exists: bool = (
            config.stitched_dem_path(key=dataset_key).is_file() or config.filled_dem_path(key=dataset_key).is_file()
        )
        reprocess: bool = processed_exists and reprocess_data()

        print(f"{LB}\n\n[DBC]: Starting Drainage Basin Calculator...\n")
        start_time = time.perf_counter()

        dem_path: Path = prepare_dem(config, dataset_key, reprocess=reprocess)

        cells, area, highest, lowest = calculate_land_statistics(dem_path)
        print(f"[DBC]: Land cells: {cells:,}")
        print(f"[DBC]: Land area: {area:,.2f} km²")

        if highest is not None and lowest is not None:
            print(f"[DBC]: Highest elevation: {highest:.2f} m")
            print(f"[DBC]: Lowest elevation: {lowest:.2f} m")

        run_d_algorithm(config, dem_path, algorithm, dataset_key)

    except KeyboardInterrupt, EOFError:
        print("\n[DBC]: Execution cancelled.")
        return 130
    except Exception as exc:
        print(f"\n[DBC]: Execution failed: {exc}", file=sys.stderr)
        return 1
    else:
        print("\n[DBC]: Execution finished")
        print(f"[DBC]: Output maps saved to: {config.paths.maps_dir}")
        return 0
    finally:
        if start_time is not None:
            elapsed = time.perf_counter() - start_time
            print(f"[DBC]: Total execution time: {elapsed:.2f} seconds.")
        print("[DBC]: Drainage Basin Calculator closing...\n\n")


if __name__ == "__main__":
    """
    Run the main function only when this script is executed directly.
    """
    raise SystemExit(main())
