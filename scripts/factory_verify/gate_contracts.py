"""Gate 4: Contract validation & generated-client drift detection."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any


def _run_shell(cmd: str, repo: Path, timeout: int) -> tuple[int, str]:
    actual = cmd.replace("{python}", sys.executable)
    proc = subprocess.run(
        actual, cwd=repo, shell=True, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
    )
    out = (proc.stdout + "\n" + proc.stderr).strip()
    return proc.returncode, out


def run_gate_contracts(repo: Path, cfg: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    c_cfg = cfg.get("contracts", {})
    timeout = int(c_cfg.get("timeout_seconds", 60))

    check_cmd = str(c_cfg.get("check_cmd", "")).strip()
    if check_cmd:
        code, out = _run_shell(check_cmd, repo, timeout)
        if code != 0:
            errors.append(f"Contract check failed (exit {code}): {out[-400:]}")

    drift_cmd = str(c_cfg.get("drift_cmd", "")).strip()
    if drift_cmd:
        code, out = _run_shell(drift_cmd, repo, timeout)
        if code != 0:
            errors.append(f"Contract drift command failed (exit {code}): {out[-400:]}")
        else:
            diff = subprocess.run(
                ["git", "diff", "--stat"], cwd=repo, capture_output=True, text=True, check=False,
            )
            if diff.stdout.strip():
                errors.append(f"Contract generated client is stale (dirty diff after drift_cmd):\n{diff.stdout.strip()}")
    return errors
