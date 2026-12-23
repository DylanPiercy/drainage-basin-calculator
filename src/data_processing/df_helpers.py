"""
df_helpers.py
~ Depression Filler Helpers
This module contains helper functions for depression_filler.py.
"""

import signal
import subprocess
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
    """Run depression filling and check the actual process exit status."""
    print(f"[Depression Filler]: Filling depressions in {dem_path.name}...")

    executable = Path(wbt.exe_path).resolve() / wbt.exe_name
    args = [
        str(executable),
        "--run=FillDepressions",
        f"--dem={dem_path.resolve()}",
        f"--output={out_path.resolve()}",
        "--fix_flats",
        "-v",
        f"--compress_rasters={wbt.get_compress_rasters()}",
    ]

    # Run the executable directly so a process killed by the OS cannot report success.
    with subprocess.Popen(
        args,
        cwd=executable.parent,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    ) as process:
        assert process.stdout is not None

        for line in process.stdout:
            _wbt_callback(line.strip())

        status = process.wait()

    # SIGKILL may indicate an out-of-memory kill, but other causes are possible.
    if status < 0 and -status == getattr(signal, "SIGKILL", None):
        raise RuntimeError(
            "[Depression Filler]: WhiteboxTools was killed (SIGKILL). "
            "Possible insufficient RAM or swap space. Check the system logs."
        )

    if status != 0:
        raise RuntimeError(f"[Depression Filler]: WhiteboxTools filling failed (exit code {status}).")
