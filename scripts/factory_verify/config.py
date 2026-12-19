"""Load docs/factory/factory.toml using stdlib tomllib (or minimal fallback)."""
from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover - Python 3.10 fallback
    tomllib = None


def _parse_minimal_toml(text: str) -> dict[str, Any]:
    root: dict[str, Any] = {}
    current = root
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            current = root
            for part in line[1:-1].split("."):
                current = current.setdefault(part.strip().strip('"'), {})
            continue
        if "=" in line:
            key, val = line.split("=", 1)
            k = key.strip().strip('"')
            v = val.strip()
            if v == "true":
                parsed: Any = True
            elif v == "false":
                parsed = False
            else:
                parsed = ast.literal_eval(v)
            current[k] = parsed
    return root


def load_factory_config(repo: Path) -> dict[str, Any]:
    cfg_path = repo / "docs" / "factory" / "factory.toml"
    if not cfg_path.is_file():
        raise FileNotFoundError(f"Missing factory config: {cfg_path}")
    raw = cfg_path.read_text(encoding="utf-8")
    if tomllib is not None:
        return tomllib.loads(raw)
    return _parse_minimal_toml(raw)


def match_any_glob(rel_posix: str, patterns: list[str]) -> bool:
    for pat in patterns:
        norm = pat.replace("\\", "/").lstrip("./")
        regex = _glob_to_regex(norm)
        if re.fullmatch(regex, rel_posix):
            return True
    return False


def _glob_to_regex(pattern: str) -> str:
    out, i, n = [], 0, len(pattern)
    while i < n:
        ch = pattern[i]
        if ch == "*" and i + 1 < n and pattern[i + 1] == "*":
            if i + 2 < n and pattern[i + 2] == "/":
                out.append("(?:.*/)?")
                i += 3
            else:
                out.append(".*")
                i += 2
        elif ch == "*":
            out.append("[^/]*")
            i += 1
        elif ch == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(ch))
            i += 1
    return "^" + "".join(out) + "$"
