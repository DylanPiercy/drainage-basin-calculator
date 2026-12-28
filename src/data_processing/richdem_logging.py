"""Capture native conditioning events and display optional progress bars."""

import json
import os
import signal
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from tqdm import tqdm

from config import Config

_LEVELS = {"debug": 0, "info": 1, "warning": 2, "error": 3}


def _display_event(event: dict[str, Any], bars: dict[tuple[str, str], tqdm], config: Config) -> None:
    """Render native events without inventing global progress percentages."""
    level = event.get("level", "debug")
    if _LEVELS.get(level, 0) < _LEVELS[config.processing.richdem_log_level]:
        return

    stage = str(event.get("stage", "Native output"))
    component = str(event.get("component", "richdem"))
    kind = event.get("event")
    message = str(event.get("message", ""))
    elapsed = event.get("elapsed_seconds", 0)
    key = (component, stage)
    show_bar = config.processing.richdem_progress and sys.stderr.isatty()

    # Dynamic BFS counters grow during traversal; show a count rather than a
    # misleading percentage/ETA. Coordinator-only counts retain their label.
    if show_bar and kind in {"progress", "complete"} and "completed" in event:
        done = int(event["completed"])
        total = int(event["total"])
        dynamic = bool(event.get("dynamic"))
        bar = bars.get(key)
        if bar is None and kind == "progress":
            bar = tqdm(
                total=None if dynamic else total,
                desc=stage,
                unit=f" {event.get('unit', 'items')}",
                leave=False,
                file=sys.stderr,
            )
            bars[key] = bar
        if bar is not None:
            if not dynamic:
                bar.total = total
            bar.update(max(0, done - bar.n))
            if kind == "complete":
                bar.close()
                bars.pop(key, None)
            else:
                return

    suffix = f" ({elapsed:.2f} s)" if kind != "raw" else ""
    tqdm.write(f"[RichDEM/{component}] {stage}: {message}{suffix}", file=sys.stderr)


def run_conditioning_logged(args: list[str], *, cwd: Path, env: dict[str, str], config: Config) -> int:
    """Save the complete merged native stream, then independently filter console output."""
    directory = config.paths.richdem_log_dir
    directory.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    log_path = directory / f"richdem-{timestamp}-{uuid4().hex[:8]}.jsonl"
    print(f"[Depression Filler]: Native log: {log_path}", flush=True)

    bars: dict[tuple[str, str], tqdm] = {}
    with (
        log_path.open("w", encoding="utf-8") as log,
        subprocess.Popen(
            args,
            cwd=cwd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            start_new_session=True,
        ) as process,
    ):
        try:
            assert process.stdout is not None
            for line in process.stdout:
                # Persist every line immediately, including DEBUG and raw MPI
                # messages, even when console display is INFO or WARNING.
                log.write(line)
                log.flush()
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    event = None
                if isinstance(event, dict) and event.get("schema") == "richdem.conditioning.v1":
                    _display_event(event, bars, config)
                else:
                    # Retain unstructured diagnostics (e.g. MPI startup errors).
                    tqdm.write(line.rstrip("\n"), file=sys.stderr)
            return process.wait()
        except BaseException:
            # Do not remove scratch directories while MPI workers are alive.
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            raise
        finally:
            for bar in bars.values():
                bar.close()
