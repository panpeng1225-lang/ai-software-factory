"""Scaffold AI Software Factory into a --new or --existing repository."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = PLUGIN_ROOT / "templates"
VERIFY_SRC = PLUGIN_ROOT / "scripts" / "factory_verify"
EXCLUDES = {
    ".git", ".venv", ".venv-win", "venv", "node_modules", "dist", "build",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "target",
}
STACK_TESTS = {
    "python": ("{python} -m unittest discover -s tests -p test_*.py", "{python} -m unittest discover -s tests -p test_*.py"),
    "node": ("npm test", "npm test"),
    "go": ("go test ./...", "go test -race ./..."),
}


def _scan_ratchet(repo: Path, default_max: int = 300) -> dict[str, int]:
    code_exts = {".py", ".ts", ".tsx", ".js", ".jsx", ".go"}
    ratchet: dict[str, int] = {}
    for folder, dirs, names in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in EXCLUDES and not d.startswith(".worktree")]
        for name in names:
            p = Path(folder) / name
            if p.suffix.lower() not in code_exts:
                continue
            rel = p.relative_to(repo).as_posix()
            if rel.startswith("factory_verify/"):
                continue
            lines = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
            if lines > default_max:
                ratchet[rel] = lines
    return dict(sorted(ratchet.items()))


def _copy_if_missing(src: Path, dst: Path, overwrite: bool = False) -> bool:
    if dst.exists() and not overwrite:
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    return True


def _install_pre_commit(repo: Path) -> bool:
    hooks_dir = repo / ".git" / "hooks"
    if not hooks_dir.is_dir():
        return False
    target = hooks_dir / "pre-commit"
    if target.exists():
        return False
    shutil.copyfile(TEMPLATES / "pre-commit-hook.sh", target)
    try:
        target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass
    return True


def init_factory(repo: Path, stack: str, existing: bool, force: bool = False) -> dict:
    repo = repo.resolve()
    repo.mkdir(parents=True, exist_ok=True)
    created: list[str] = []

    verify_dst = repo / "factory_verify"
    if verify_dst.exists() and force:
        shutil.rmtree(verify_dst)
    if not verify_dst.exists():
        shutil.copytree(VERIFY_SRC, verify_dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        created.append("factory_verify/")

    for src_name, rel_dst in (
        ("AGENTS.md", "AGENTS.md"),
        ("ARCHITECTURE.md", "ARCHITECTURE.md"),
        ("TASK_DISPATCH.md", "docs/factory/TASK_DISPATCH.md"),
        ("EXECUTION_REPORT.md", "docs/factory/EXECUTION_REPORT.md"),
        (".gitattributes", ".gitattributes"),
    ):
        if _copy_if_missing(TEMPLATES / src_name, repo / rel_dst, overwrite=force):
            created.append(rel_dst)

    if not existing:
        gi = repo / ".gitignore"
        if not gi.exists():
            gi.write_text("__pycache__/\n*.pyc\n.pytest_cache/\n.factory_metrics.jsonl\n.venv*/\nnode_modules/\n", encoding="utf-8")
            created.append(".gitignore")
        for sub in ("contracts", "core", "tests/acceptance"):
            (repo / sub).mkdir(parents=True, exist_ok=True)
        if stack == "python":
            for pkg in ("contracts/__init__.py", "core/__init__.py", "tests/__init__.py", "tests/acceptance/__init__.py"):
                p = repo / pkg
                if not p.exists():
                    p.write_text("", encoding="utf-8")
                    created.append(pkg)

    ratchet = _scan_ratchet(repo) if existing else {}
    toml_dst = repo / "docs" / "factory" / "factory.toml"
    if not toml_dst.exists() or force:
        fast_cmd, full_cmd = STACK_TESTS[stack]
        raw = (TEMPLATES / "factory.toml").read_text(encoding="utf-8")
        raw = (raw.replace("__PROJECT_NAME__", repo.name)
                  .replace("__STACK__", stack)
                  .replace("__FAST_CMD__", fast_cmd)
                  .replace("__FULL_CMD__", full_cmd))
        if ratchet:
            lines = "\n".join(f'"{k}" = {v}' for k, v in ratchet.items())
            raw = raw.replace(
                "[limits.ratchet_max_lines]\n# Legacy files already exceeding default_max_lines are grandfathered here (only allowed to shrink).",
                f"[limits.ratchet_max_lines]\n{lines}",
            )
        toml_dst.parent.mkdir(parents=True, exist_ok=True)
        toml_dst.write_bytes(raw.replace("\r\n", "\n").encode("utf-8"))
        created.append("docs/factory/factory.toml")

    hook_installed = _install_pre_commit(repo)
    return {
        "repo": str(repo), "mode": "existing" if existing else "new", "stack": stack,
        "created": created, "ratchet_grandfathered": ratchet, "pre_commit_installed": hook_installed,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Initialize AI Software Factory in a repository")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--new", action="store_true", help="Scaffold a brand-new repository")
    mode.add_argument("--existing", action="store_true", help="Adopt factory in an existing repo with ratchet grandfathering")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--stack", choices=("python", "node", "go"), default="python")
    parser.add_argument("--force", action="store_true", help="Overwrite existing factory files")
    args = parser.parse_args(argv)
    summary = init_factory(args.repo, args.stack, existing=args.existing, force=args.force)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
