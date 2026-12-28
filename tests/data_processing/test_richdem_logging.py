"""Verify native logs are preserved independently of console verbosity."""

import json
import os
import sys
from pathlib import Path

from config import Config, PathConfig, ProcessingConfig
from data_processing.richdem_logging import run_conditioning_logged


def test_native_log_retains_debug_events(tmp_path: Path, capsys) -> None:
    config = Config(
        paths=PathConfig(
            dem_dataset_dir=tmp_path / "dem",
            wbm_dataset_dir=tmp_path / "wbm",
            processing_dir=tmp_path / "processing",
            richdem_log_dir=tmp_path / "logs",
        ),
        processing=ProcessingConfig(richdem_log_level="info", richdem_progress=False),
    )
    events = [
        {"schema": "richdem.conditioning.v1", "component": "depression_filler",
         "stage": "Native output", "event": "raw", "level": "debug", "message": "raw diagnostic"},
        {"schema": "richdem.conditioning.v1", "component": "flat_resolver",
         "stage": "Validation", "event": "complete", "level": "info",
         "message": "completed", "elapsed_seconds": 1.5},
    ]
    script = "import sys; print(" + repr("\n".join(map(json.dumps, events))) + "); sys.exit(7)"
    assert run_conditioning_logged(
        [sys.executable, "-c", script], cwd=tmp_path, env=os.environ.copy(), config=config
    ) == 7
    log, = config.paths.richdem_log_dir.glob("*.jsonl")
    assert [json.loads(line) for line in log.read_text().splitlines()] == events
    output = capsys.readouterr().err
    assert "raw diagnostic" not in output
    assert "Validation: completed" in output
