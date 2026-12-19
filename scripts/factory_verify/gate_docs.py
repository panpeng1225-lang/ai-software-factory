"""Gate 2: Governance doc anti-sprawl & line-limit enforcement."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .config import match_any_glob

DEFAULT_EXCLUDES = {
    ".git", ".venv", ".venv-win", "venv", "node_modules", "dist", "build",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".next", "target",
}


def run_gate_docs(repo: Path, cfg: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    docs_cfg = cfg.get("docs", {})
    governance: dict[str, int] = docs_cfg.get("governance", {
        "AGENTS.md": 50,
        "ARCHITECTURE.md": 80,
        "docs/factory/TASK_DISPATCH.md": 120,
        "docs/factory/EXECUTION_REPORT.md": 100,
    })
    optional_ref: dict[str, int] = docs_cfg.get("optional_governance", {
        "docs/CORE_REFERENCE.md": 150,
    })
    product_globs: list[str] = docs_cfg.get("product_doc_globs", [
        "README.md", "CHANGELOG.md", "LICENSE.md", ".github/**/*.md", "docs/public/**/*.md",
    ])
    excludes = DEFAULT_EXCLUDES | set(cfg.get("exclude_dirs", []))

    for rel, max_lines in governance.items():
        p = repo / rel
        if not p.is_file():
            errors.append(f"Missing required governance doc: {rel}")
            continue
        lines = len(p.read_text(encoding="utf-8").splitlines())
        if lines > max_lines:
            errors.append(f"Governance doc exceeds line limit: {rel} ({lines} > {max_lines})")

    for rel, max_lines in optional_ref.items():
        p = repo / rel
        if p.is_file():
            lines = len(p.read_text(encoding="utf-8").splitlines())
            if lines > max_lines:
                errors.append(f"Reference doc exceeds line limit: {rel} ({lines} > {max_lines})")

    allowed_exact = set(governance) | set(optional_ref)
    for folder, dirs, names in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in excludes and not d.startswith(".worktree")]
        for name in names:
            if not name.lower().endswith(".md"):
                continue
            rel = (Path(folder) / name).relative_to(repo).as_posix()
            if rel in allowed_exact or match_any_glob(rel, product_globs):
                continue
            errors.append(f"Unauthorized markdown sprawl: {rel} (not in governance or product_doc_globs)")
    return errors
