"""Gate 5: Tiered test execution (--fast vs --full) with test-count extraction."""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


def _extract_test_counts(output: str) -> tuple[int | None, int | None]:
    m = re.search(r"Ran\s+(\d+)\s+tests?", output)
    if m:
        skips = re.search(r"skipped=(\d+)", output)
        return int(m.group(1)), int(skips.group(1)) if skips else 0
    passed = re.search(r"(\d+)\s+passed", output)
    if passed:
        skipped = re.search(r"(\d+)\s+skipped", output)
        return int(passed.group(1)), int(skipped.group(1)) if skipped else 0
    return None, None


def run_gate_tests(repo: Path, cfg: dict[str, Any], mode: str = "fast") -> tuple[list[str], dict[str, Any]]:
    t_cfg = cfg.get("tests", {})
    cmd = str(t_cfg.get("full_cmd" if mode == "full" else "fast_cmd", "")).strip()
    timeout = int(t_cfg.get("full_timeout_seconds" if mode == "full" else "fast_timeout_seconds", 120))
    if not cmd:
        return [], {"executed": False, "tests_run": None, "tests_skipped": None}

    actual = cmd.replace("{python}", sys.executable)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    try:
        proc = subprocess.run(
            actual, cwd=repo, env=env, shell=True, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return [f"Gate 5 ({mode}) timed out after {timeout}s"], {"executed": True, "timeout": True}

    combined = (proc.stdout + "\n" + proc.stderr).strip()
    ran, skipped = _extract_test_counts(combined)
    meta = {"executed": True, "mode": mode, "returncode": proc.returncode,
            "tests_run": ran, "tests_skipped": skipped, "tail": combined[-1200:]}
    if proc.returncode != 0:
        return [f"Gate 5 ({mode}) tests failed (exit {proc.returncode}):\n{combined[-800:]}"], meta
    return [], meta
