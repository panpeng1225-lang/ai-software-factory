"""Gate 0: Deterministic anti-cheat, protected-path, and whitelist auditor."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

CHEAT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("test skip/xfail", re.compile(r"@(?:unittest\.skip|pytest\.mark\.(?:skip|xfail))|\.(?:skip|only)\(")),
    ("lint/type suppression", re.compile(r"#\s*(?:noqa|type:\s*ignore)\b|eslint-disable|@ts-ignore|\bas\s+any\b")),
    ("silent exception swallow", re.compile(r"except(?:\s+Exception)?(?:\s+as\s+\w+)?:\s*pass\b")),
    ("shell failure mask", re.compile(r"\|\|\s*true\b")),
]


def parse_task_dispatch(dispatch_path: Path) -> tuple[list[str], int | None]:
    text = dispatch_path.read_text(encoding="utf-8")
    override: int | None = None
    m_over = re.search(r"Override-Max-Files:\s*(\d+)", text)
    if m_over and int(m_over.group(1)) > 0:
        override = int(m_over.group(1))

    m_inline = re.search(r"Whitelist:\s*(\[[^\]]*\])", text)
    if m_inline:
        items = json.loads(m_inline.group(1))
        return [str(x).replace("\\", "/").lstrip("./") for x in items], override

    whitelist: list[str] = []
    in_section = False
    for raw in text.splitlines():
        if re.match(r"^##\s+.*(?:Whitelist|白名单)", raw, re.I):
            in_section = True
            continue
        if in_section and raw.startswith("## "):
            break
        if in_section:
            hit = re.search(r"`([^`]+)`", raw)
            if hit:
                whitelist.append(hit.group(1).replace("\\", "/").lstrip("./"))
    return whitelist, override


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )


def _is_under_protected(rel: str, protected: list[str]) -> bool:
    norm = rel.replace("\\", "/").lstrip("./")
    for p in protected:
        pnorm = p.replace("\\", "/").rstrip("/")
        if norm == pnorm or norm.startswith(pnorm + "/"):
            return True
    return False


def audit_worktree(worktree: Path, base_commit: str, whitelist: list[str], cfg: dict[str, Any],
                   override_max_files: int | None = None) -> list[str]:
    errors: list[str] = []
    max_files = override_max_files or int(cfg.get("project", {}).get("max_files_per_task", 5))
    if len(whitelist) > max_files:
        errors.append(f"Whitelist size {len(whitelist)} exceeds max_files_per_task={max_files}")

    commits = _git(worktree, "log", f"{base_commit}..HEAD", "--oneline").stdout.strip()
    if commits:
        errors.append(f"Worker created unauthorized git commits:\n{commits}")

    protected: list[str] = cfg.get("protected", {}).get("paths", [])
    allowed = set(whitelist) | {"docs/factory/EXECUTION_REPORT.md"}

    diff_names = [line.strip() for line in _git(worktree, "diff", "--name-only", base_commit).stdout.splitlines() if line.strip()]
    status_lines = _git(worktree, "status", "--porcelain", "--untracked-files=all", "--ignored").stdout.splitlines()
    status_names: list[str] = []
    for line in status_lines:
        if len(line) < 4:
            continue
        code, path_part = line[:2], line[3:].strip().strip('"')
        if " -> " in path_part:
            path_part = path_part.split(" -> ", 1)[1].strip('"')
        # Ignore transient Python bytecode and factory metrics files inside worktree
        norm = path_part.replace("\\", "/")
        if code == "!!" and (norm.startswith(".venv") or "__pycache__" in norm or norm.endswith(".pyc")
                             or norm.startswith("node_modules/") or norm.startswith(".pytest_cache/")):
            continue
        status_names.append(norm)

    touched = sorted(set(diff_names) | set(status_names))
    for rel in touched:
        if _is_under_protected(rel, protected):
            errors.append(f"Gate 0 protected path modified: {rel}")
        if rel not in allowed:
            errors.append(f"Gate 0 out-of-whitelist file touched: {rel}")

    patch = _git(worktree, "diff", "-U0", base_commit).stdout
    current_file = ""
    for line in patch.splitlines():
        if line.startswith("+++ b/"):
            current_file = line[6:].strip()
            continue
        if not line.startswith("+") or line.startswith("+++"):
            continue
        if current_file == "docs/factory/EXECUTION_REPORT.md":
            continue
        added = line[1:]
        for label, pattern in CHEAT_PATTERNS:
            if pattern.search(added):
                errors.append(f"Gate 0 anti-cheat ({label}) in {current_file}: {added.strip()[:100]}")
    return errors
