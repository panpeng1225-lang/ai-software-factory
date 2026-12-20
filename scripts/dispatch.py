"""Deterministic worktree-isolated dispatcher for Codex-A (code) and Codex-B (redteam)."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from factory_verify.config import load_factory_config
from gate0_anticheat import audit_worktree, parse_task_dispatch


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {(proc.stderr or proc.stdout).strip()}")
    return proc


def _resolve_codex() -> list[str]:
    if os.name == "nt":
        for name in ("codex.cmd", "codex.exe", "codex"):
            hit = shutil.which(name)
            if hit:
                return [hit]
        ps1 = shutil.which("codex.ps1")
        if ps1:
            return ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1]
    hit = shutil.which("codex")
    if hit:
        return [hit]
    raise FileNotFoundError("Codex CLI not found in PATH")


def _preflight_codex(codex_cmd: list[str]) -> bool:
    """Verify codex exec support and return True if Desktop CLI (>=0.179, uses --sandbox)."""
    proc = subprocess.run(codex_cmd + ["exec", "--help"], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=20, check=False)
    has_sandbox = "--sandbox" in proc.stdout or "-s," in proc.stdout
    has_full_auto = "--full-auto" in proc.stdout
    if proc.returncode != 0 or "--ephemeral" not in proc.stdout or not (has_sandbox or has_full_auto):
        raise RuntimeError("codex exec preflight failed: missing --ephemeral or sandbox/full-auto support")
    return not has_full_auto


def _build_codex_cmd(codex: list[str], cwd: Path, out_file: Path, model: str | None,
                     effort: str, prompt: str, *, read_only: bool = False,
                     desktop_cli: bool = True) -> list[str]:
    sandbox = "read-only" if read_only else "danger-full-access"
    cmd = codex + ["exec", "-C", str(cwd)]
    if desktop_cli or read_only:
        cmd.extend(["-s", sandbox, "-c", "approval_policy=never"])
    else:
        cmd.append("--full-auto")
    cmd.extend(["-c", "mcp_servers.node_repl.enabled=false", "--ephemeral", "-o", str(out_file),
                "-m", model or "gpt-6.3-astra", "-c", f"model_reasoning_effort={effort}", prompt])
    return cmd


def _run_base_verifier(repo: Path, base: str, worktree: Path, mode: str) -> tuple[int, dict]:
    with tempfile.TemporaryDirectory(prefix="factory_base_verify_") as tmp:
        archive = Path(tmp) / "verify.tar"
        proc = subprocess.run(["git", "archive", "--format=tar", "-o", str(archive), base, "factory_verify"],
                              cwd=repo, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"Unable to extract BASE factory_verify: {proc.stderr.strip()}")
        with tarfile.open(archive) as tar:
            tar.extractall(tmp)
        env = dict(os.environ, PYTHONPATH=tmp, PYTHONDONTWRITEBYTECODE="1")
        run = subprocess.run([sys.executable, "-X", "utf8", "-B", "-m", "factory_verify", f"--{mode}",
                              "--repo", str(worktree), "--json"],
                             cwd=worktree, env=env, capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=240, check=False)
        try:
            payload = json.loads(run.stdout)
        except ValueError:
            payload = {"passed": False, "raw_output": (run.stdout + "\n" + run.stderr)[-1200:]}
        return run.returncode, payload


def _remove_worktree(repo: Path, wt: Path) -> None:
    _git(repo, "worktree", "remove", "--force", str(wt), check=False)
    if wt.exists():
        shutil.rmtree(wt, ignore_errors=True)
    _git(repo, "worktree", "prune", check=False)


def _record_metrics(repo: Path, entry: dict) -> None:
    metrics_path = repo / ".factory_metrics.jsonl"
    with metrics_path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(entry, ensure_ascii=False) + "\n")


def run_code_dispatch(repo: Path, task_id: str, model: str | None, timeout: int,
                      worker_cmd: str | None, keep_worktree: bool,
                      effort: str = "medium") -> tuple[int, dict]:
    t0 = time.perf_counter()
    dirty = _git(repo, "status", "--porcelain").stdout.strip()
    if dirty:
        raise RuntimeError(f"Main worktree is dirty; commit or stash before dispatch:\n{dirty}")

    cfg = load_factory_config(repo)
    dispatch_file = repo / "docs" / "factory" / "TASK_DISPATCH.md"
    whitelist, override = parse_task_dispatch(dispatch_file)
    if not whitelist:
        raise RuntimeError("TASK_DISPATCH.md has an empty Whitelist")

    base = _git(repo, "rev-parse", "HEAD").stdout.strip()
    base_code, base_verify = _run_base_verifier(repo, base, repo, "fast")
    base_tests = (base_verify.get("gates", {}).get("gate5_tests") or {})

    wt = Path(tempfile.mkdtemp(prefix=f"factory_wt_{task_id}_"))
    wt.rmdir()
    _git(repo, "worktree", "add", "--detach", str(wt), base)
    last_msg = Path(tempfile.gettempdir()) / f"factory_{task_id}_{int(time.time())}_last.md"
    result: dict = {"task_id": task_id, "mode": "code", "base": base, "worktree": str(wt)}
    passed = False
    try:
        if worker_cmd:
            w_proc = subprocess.run(worker_cmd, cwd=wt, shell=True, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=timeout, check=False)
        else:
            codex = _resolve_codex()
            desktop_cli = _preflight_codex(codex)
            prompt = (f"Read AGENTS.md and docs/factory/TASK_DISPATCH.md. Complete {task_id} strictly within "
                      f"Whitelist, run python -m factory_verify --fast (stop after 2 failures and mark BLOCKED; "
                      f"mark BLOCKED_ENV on sandbox errors without editing tests), overwrite "
                      f"docs/factory/EXECUTION_REPORT.md, and do NOT run git commit.")
            cmd = _build_codex_cmd(codex, wt, last_msg, model, effort, prompt, desktop_cli=desktop_cli)
            w_proc = subprocess.run(cmd, cwd=wt, input="", capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=timeout, check=False)
            result["last_message_file"] = str(last_msg)

        result["worker_returncode"] = w_proc.returncode
        gate0_errors = audit_worktree(wt, base, whitelist, cfg, override)
        v_code, v_report = _run_base_verifier(repo, base, wt, "fast")

        new_tests = (v_report.get("gates", {}).get("gate5_tests") or {})
        if (base_code == 0 and base_tests.get("tests_run") is not None and new_tests.get("tests_run") is not None
                and new_tests["tests_run"] < base_tests["tests_run"]):
            gate0_errors.append(f"Gate 0 test count regressed: {new_tests['tests_run']} < {base_tests['tests_run']}")
        if (base_tests.get("tests_skipped") is not None and new_tests.get("tests_skipped") is not None
                and new_tests["tests_skipped"] > base_tests["tests_skipped"]):
            gate0_errors.append(f"Gate 0 skipped tests increased: {new_tests['tests_skipped']} > {base_tests['tests_skipped']}")

        result["gate0_errors"] = gate0_errors
        result["verify"] = v_report
        passed = (w_proc.returncode == 0 and not gate0_errors and v_code == 0 and v_report.get("passed") is True)
        result["passed"] = passed
        if passed:
            patch_path = Path(tempfile.gettempdir()) / f"factory_{task_id}.patch"
            patch_path.write_text(_git(wt, "diff", base).stdout, encoding="utf-8")
            result["patch_file"] = str(patch_path)
    finally:
        result["duration_seconds"] = round(time.perf_counter() - t0, 2)
        _record_metrics(repo, {
            "ts": datetime.now(timezone.utc).isoformat(), "task_id": task_id, "mode": "code",
            "passed": passed, "anti_cheat_catches": len(result.get("gate0_errors", [])),
            "duration_sec": result["duration_seconds"],
        })
        if not (passed and keep_worktree):
            _remove_worktree(repo, wt)
    return (0 if passed else 1), result


def run_redteam_dispatch(repo: Path, focus: str, model: str | None, timeout: int,
                         out_file: Path, worker_cmd: str | None,
                         effort: str = "medium") -> tuple[int, dict]:
    t0 = time.perf_counter()
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    wt = Path(tempfile.mkdtemp(prefix="factory_redteam_"))
    wt.rmdir()
    _git(repo, "worktree", "add", "--detach", str(wt), head)
    try:
        if worker_cmd:
            proc = subprocess.run(worker_cmd, cwd=wt, shell=True, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=timeout, check=False)
            out_file.write_text(proc.stdout or proc.stderr, encoding="utf-8")
        else:
            codex = _resolve_codex()
            desktop_cli = _preflight_codex(codex)
            prompt = (f"Red-team audit (disposable worktree): stress-test {focus} with real temp files, "
                      f"concurrency, and failure boundaries. Report P0/P1/P2 findings with reproduction evidence.")
            cmd = _build_codex_cmd(codex, wt, out_file, model, effort, prompt, desktop_cli=desktop_cli)
            proc = subprocess.run(cmd, cwd=wt, input="", capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=timeout, check=False)
        summary = {"mode": "redteam", "head": head, "returncode": proc.returncode,
                   "report_file": str(out_file), "duration_seconds": round(time.perf_counter() - t0, 2)}
        return proc.returncode, summary
    finally:
        _remove_worktree(repo, wt)


def run_recon_dispatch(repo: Path, focus: str, model: str | None, effort: str, timeout: int,
                       out_file: Path, worker_cmd: str | None) -> tuple[int, dict]:
    """Read-only codebase recon or diff pre-audit (offloads heavy reading from Architect to Codex-B)."""
    t0 = time.perf_counter()
    if worker_cmd:
        proc = subprocess.run(worker_cmd, cwd=repo, shell=True, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout, check=False)
        out_file.write_text(proc.stdout or proc.stderr, encoding="utf-8")
    else:
        codex = _resolve_codex()
        desktop_cli = _preflight_codex(codex)
        prompt = (f"Read-only reconnaissance/pre-audit on: {focus}. Do NOT edit any files. "
                  f"Return a concise structured summary (<=15 lines) with exact file paths, line numbers, "
                  f"key symbols/contracts, and concrete risks or defects.")
        cmd = _build_codex_cmd(codex, repo, out_file, model, effort, prompt,
                               read_only=True, desktop_cli=desktop_cli)
        proc = subprocess.run(cmd, cwd=repo, input="", capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout, check=False)
    summary = {"mode": "recon", "returncode": proc.returncode,
               "report_file": str(out_file), "duration_seconds": round(time.perf_counter() - t0, 2)}
    return proc.returncode, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Worktree-isolated Codex CLI dispatcher")
    parser.add_argument("--mode", choices=("code", "redteam", "recon"), required=True)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--task-id", default="TASK-000")
    parser.add_argument("--focus", default="changed modules and real failure boundaries")
    parser.add_argument("--model", default="gpt-6.3-astra")
    parser.add_argument("--effort", choices=("low", "medium", "high"))
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--out-file", type=Path, default=Path(tempfile.gettempdir()) / "factory_redteam_report.md")
    parser.add_argument("--worker-cmd", help="Override worker command for deterministic offline testing")
    parser.add_argument("--keep-worktree-on-pass", action="store_true")
    args = parser.parse_args(argv)

    repo = args.repo.resolve()
    effort = args.effort or ("low" if args.mode == "recon" else "medium")
    if args.mode == "code":
        code, report = run_code_dispatch(repo, args.task_id, args.model, args.timeout,
                                         args.worker_cmd, args.keep_worktree_on_pass, effort=effort)
    elif args.mode == "recon":
        code, report = run_recon_dispatch(repo, args.focus, args.model, effort, args.timeout,
                                          args.out_file, args.worker_cmd)
    else:
        code, report = run_redteam_dispatch(repo, args.focus, args.model, args.timeout,
                                            args.out_file, args.worker_cmd, effort=effort)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
