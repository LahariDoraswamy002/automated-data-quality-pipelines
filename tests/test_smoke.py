"""Smoke tests verifying the expectations runner and monitoring layer."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path


def test_run_expectations_raw_returns_zero():
    result = subprocess.run(
        ["python", "-m", "src.quality.run_expectations", "--layer", "raw"],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert Path("reports/ge_results_raw.json").exists()
    data = json.loads(Path("reports/ge_results_raw.json").read_text())
    assert data["layer"] == "raw"


def test_dq_summary_renders():
    result = subprocess.run(
        ["python", "-m", "src.monitoring.quality_metrics"],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert Path("reports/dq_summary.html").exists()
    assert Path("reports/dq_summary.json").exists()
