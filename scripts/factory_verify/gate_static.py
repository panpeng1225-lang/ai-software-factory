"""Gate 3: Static syntax, AST boundaries, ratchet line limits, monkey-patch & encoding locks."""
from __future__ import annotations

import ast
import os
from pathlib import Path
from typing import Any

from .config import match_any_glob
from .gate_docs import DEFAULT_EXCLUDES

TEXT_EXTS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".md", ".toml",
    ".json", ".yaml", ".yml", ".css", ".html", ".sh", ".sql",
}


def _check_encoding(rel: str, data: bytes, enc_cfg: dict[str, Any]) -> list[str]:
    errs: list[str] = []
    crlf_globs = enc_cfg.get("crlf_globs", ["*.cmd", "**/*.cmd", "*.bat", "**/*.bat"])
    utf16_globs = enc_cfg.get("utf16le_bom_globs", ["*.vbs", "**/*.vbs"])

    if match_any_glob(rel, utf16_globs):
        if data.startswith(b"\xff\xfe"):
            return []
        try:
            data.decode("ascii")
        except UnicodeDecodeError:
            errs.append(f"Encoding violation: {rel} contains non-ASCII without UTF-16-LE BOM")
        return errs

    if match_any_glob(rel, crlf_globs):
        if b"\n" in data.replace(b"\r\n", b""):
            errs.append(f"Line-ending violation: {rel} must use Windows CRLF (\\r\\n)")
        return errs

    if Path(rel).suffix.lower() in TEXT_EXTS:
        if data.startswith(b"\xef\xbb\xbf") or data.startswith((b"\xff\xfe", b"\xfe\xff")):
            errs.append(f"Encoding violation: {rel} must be UTF-8 without BOM")
        else:
            try:
                data.decode("utf-8")
            except UnicodeDecodeError:
                errs.append(f"Encoding violation: {rel} is not valid UTF-8")
    return errs


def _check_python_ast(rel: str, text: str, boundaries: dict[str, list[str]], mp_limit: int) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError as exc:
        return [f"Python syntax error in {rel}:{exc.lineno}: {exc.msg}"], []

    top_pkg = rel.split("/", 1)[0]
    forbidden = set(boundaries.get(top_pkg, []))
    imports: set[str] = set()
    monkey_patches = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name.split(".", 1)[0])
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            imports.add(node.module.split(".", 1)[0])
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name):
                    if target.value.id in imports:
                        monkey_patches += 1
    for bad in sorted(forbidden & imports):
        errors.append(f"AST boundary violation: {rel} must not import '{bad}'")
    if mp_limit > 0 and monkey_patches >= mp_limit:
        warnings.append(f"Glue circuit-breaker warning: {rel} has {monkey_patches} module monkey-patches (>= {mp_limit})")
    return errors, warnings


def run_gate_static(repo: Path, cfg: dict[str, Any]) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    limits_cfg = cfg.get("limits", {})
    default_max = int(limits_cfg.get("default_max_lines", 300))
    glob_limits: dict[str, int] = limits_cfg.get("glob_max_lines", {})
    ratchet: dict[str, int] = limits_cfg.get("ratchet_max_lines", {})
    code_exts = set(limits_cfg.get("code_extensions", [".py", ".ts", ".tsx", ".js", ".jsx", ".go"]))
    boundaries: dict[str, list[str]] = cfg.get("boundaries", {})
    enc_cfg = cfg.get("encoding", {})
    mp_limit = int(cfg.get("circuit_breaker", {}).get("max_monkey_patches_per_file", 3))
    excludes = DEFAULT_EXCLUDES | set(cfg.get("exclude_dirs", []))
    frozen_set = set()
    baseline = repo / cfg.get("frozen", {}).get("baseline_file", ".frozen_baseline.json")
    if baseline.is_file():
        import json
        try:
            frozen_set = set(json.loads(baseline.read_text(encoding="utf-8")).get("frozen_files", {}))
        except Exception:
            pass

    for folder, dirs, names in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in excludes and not d.startswith(".worktree")]
        for name in names:
            path = Path(folder) / name
            rel = path.relative_to(repo).as_posix()
            data = path.read_bytes()
            errors.extend(_check_encoding(rel, data, enc_cfg))
            if path.suffix.lower() not in code_exts or rel in frozen_set:
                continue
            text = data.decode("utf-8", errors="replace")
            line_count = len(text.splitlines())
            max_allowed = ratchet.get(rel)
            if max_allowed is None:
                for pat, limit in glob_limits.items():
                    if match_any_glob(rel, [pat]):
                        max_allowed = int(limit)
                        break
            if max_allowed is None:
                max_allowed = default_max
            if line_count > max_allowed:
                errors.append(f"Line limit exceeded: {rel} ({line_count} > {max_allowed})")
            if path.suffix.lower() == ".py":
                ast_errs, ast_warns = _check_python_ast(rel, text, boundaries, mp_limit)
                errors.extend(ast_errs)
                warnings.extend(ast_warns)
    return errors, warnings
