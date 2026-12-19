"""CLI entry point for modular 5-gate factory verification."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .config import load_factory_config
from .gate_contracts import run_gate_contracts
from .gate_docs import run_gate_docs
from .gate_frozen import run_gate_frozen
from .gate_static import run_gate_static
from .gate_tests import run_gate_tests


def run_all(repo: Path, mode: str = "fast") -> tuple[int, dict]:
    t0 = time.perf_counter()
    cfg = load_factory_config(repo)
    report: dict = {"mode": mode, "repo": str(repo), "gates": {}, "warnings": []}
    failed = False

    def record(name: str, errs: list[str], started: float, extra: dict | None = None):
        nonlocal failed
        elapsed = round(time.perf_counter() - started, 3)
        ok = not errs
        if not ok:
            failed = True
        report["gates"][name] = {"passed": ok, "seconds": elapsed, "errors": errs, **(extra or {})}

    s = time.perf_counter()
    record("gate1_frozen", run_gate_frozen(repo, cfg), s)

    s = time.perf_counter()
    record("gate2_docs", run_gate_docs(repo, cfg), s)

    s = time.perf_counter()
    static_errs, static_warns = run_gate_static(repo, cfg)
    report["warnings"].extend(static_warns)
    record("gate3_static", static_errs, s)

    s = time.perf_counter()
    record("gate4_contracts", run_gate_contracts(repo, cfg), s)

    s = time.perf_counter()
    test_errs, test_meta = run_gate_tests(repo, cfg, mode=mode)
    record("gate5_tests", test_errs, s, extra=test_meta)

    report["total_seconds"] = round(time.perf_counter() - t0, 3)
    report["passed"] = not failed
    return (0 if not failed else 1), report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AI Software Factory modular verifier")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--fast", action="store_true", help="Run fast gates + fast test suite (default)")
    group.add_argument("--full", action="store_true", help="Run full gates + full integration suite")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--json", dest="as_json", action="store_true")
    args = parser.parse_args(argv)

    mode = "full" if args.full else "fast"
    code, report = run_all(args.repo.resolve(), mode=mode)
    if args.as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for name, info in report["gates"].items():
            tag = "PASS" if info["passed"] else "FAIL"
            print(f"[{tag}] {name} ({info['seconds']:.2f}s)")
            for err in info["errors"]:
                print(f"  - {err}")
        for warn in report["warnings"]:
            print(f"[WARN] {warn}")
        summary = "ALL PASS" if report["passed"] else "FAILED"
        print(f"[{summary}] factory_verify --{mode} completed in {report['total_seconds']:.2f}s")
    return code


if __name__ == "__main__":
    sys.exit(main())
