"""Gate 1: Frozen baseline SHA-256 verification (CRLF-normalized for cross-OS safety)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def file_sha256_normalized(path: Path) -> str:
    data = path.read_bytes()
    # Normalize CRLF -> LF on text-like files so Windows/macOS checkouts match.
    if b"\x00" not in data[:4096]:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def run_gate_frozen(repo: Path, cfg: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    frozen_cfg = cfg.get("frozen", {})
    baseline_rel = frozen_cfg.get("baseline_file", ".frozen_baseline.json")
    baseline_path = repo / baseline_rel
    if not baseline_path.is_file():
        if frozen_cfg.get("required", False):
            return [f"Missing required frozen baseline file: {baseline_rel}"]
        return []
    try:
        payload = json.loads(baseline_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"Invalid frozen baseline JSON ({baseline_rel}): {exc}"]

    frozen_files = payload.get("frozen_files", {})
    if not isinstance(frozen_files, dict):
        return [f"frozen_files must be an object in {baseline_rel}"]

    for rel, expected in frozen_files.items():
        target = repo / rel
        if not target.is_file():
            errors.append(f"Frozen file missing: {rel}")
            continue
        actual = file_sha256_normalized(target)
        raw_actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual != expected and raw_actual != expected:
            errors.append(f"Frozen file modified: {rel} (expected {expected[:12]}, got {actual[:12]})")
    return errors
