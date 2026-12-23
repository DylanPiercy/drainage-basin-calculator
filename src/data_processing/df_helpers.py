"""
df_helpers.py
~ Depression Filler Helpers
This module contains helper functions for depression_filler.py.
"""

from pathlib import Path

import whitebox

from config import Config


def _wbt_callback(msg: str) -> None:
    """
    A custom callback function for WhiteboxTools to handle progress messages.
    Limits the output to avoid flooding the console.
    Only has an effect if verbose is set to True in WhiteboxTools initialisation.
    """
    if "%" not in msg:
        print(msg, flush=True)


def init_wbt(config: Config) -> whitebox.WhiteboxTools:
    """Initialise WhiteboxTools using the configured worker count."""
    print("[Depression Filler]: Initialising WhiteboxTools...")

    try:
        wbt = whitebox.WhiteboxTools()
    except Exception as exc:
        raise RuntimeError("[Depression Filler]: Failed to initialise WhiteboxTools") from exc

    wbt.verbose = True

    if wbt.set_max_procs(config.processing.workers) != 0:
        raise RuntimeError("[Depression Filler]: Failed to configure WhiteboxTools workers.")

    return wbt


def wbt_fill(wbt: whitebox.WhiteboxTools, dem_path: Path, out_path: Path) -> None:
    """Run the existing WhiteboxTools depression-filling algorithm."""
    print(f"[Depression Filler]: Filling depressions in {dem_path.name}...")

    status = wbt.fill_depressions(dem=str(dem_path), output=str(out_path), callback=_wbt_callback)

    if status != 0:
        raise RuntimeError(f"[Depression Filler]: WhiteboxTools filling failed (status {status}).")
