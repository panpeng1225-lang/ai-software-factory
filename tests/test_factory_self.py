"""End-to-end self-tests for AI Software Factory (real git worktrees, zero mocks)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = PLUGIN_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from dispatch import run_code_dispatch, run_redteam_dispatch
from factory_verify.__main__ import run_all
from init_factory import init_factory


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


def _init_git_repo(repo: Path) -> None:
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@factory.local")
    _git(repo, "config", "user.name", "Factory Test")


def _commit_all(repo: Path, msg: str) -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", msg)


class FactorySelfTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="factory_selftest_")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()

    def test_bootstrap_new_and_gates(self):
        repo = self.root / "new_app"
        repo.mkdir()
        _init_git_repo(repo)
        res = init_factory(repo, stack="python", existing=False)
        self.assertTrue(res["pre_commit_installed"])
        (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
        (repo / "tests" / "test_ok.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test_one(self): self.assertEqual(1, 1)\n",
            encoding="utf-8",
        )
        code, report = run_all(repo, mode="fast")
        self.assertEqual(code, 0, report)

        # Gate 2: unauthorized doc sprawl rejected; product doc allowed
        (repo / "docs" / "public").mkdir(parents=True, exist_ok=True)
        (repo / "docs" / "public" / "guide.md").write_text("# Guide\n", encoding="utf-8")
        self.assertEqual(run_all(repo, "fast")[0], 0)
        (repo / "RANDOM_LOG.md").write_text("sprawl\n", encoding="utf-8")
        code, rep = run_all(repo, "fast")
        self.assertEqual(code, 1)
        self.assertFalse(rep["gates"]["gate2_docs"]["passed"])
        (repo / "RANDOM_LOG.md").unlink()

        # Gate 3: OS script encoding checks (.cmd CRLF, .vbs UTF-16-LE BOM)
        (repo / "bad.cmd").write_bytes(b"@echo off\necho hi\n")
        self.assertEqual(run_all(repo, "fast")[0], 1)
        (repo / "bad.cmd").write_bytes(b"@echo off\r\necho hi\r\n")
        self.assertEqual(run_all(repo, "fast")[0], 0)

        (repo / "bad.vbs").write_bytes("MsgBox \"中文\"\r\n".encode("utf-8"))
        self.assertEqual(run_all(repo, "fast")[0], 1)
        (repo / "bad.vbs").write_bytes(b"\xff\xfe" + "MsgBox \"中文\"\r\n".encode("utf-16le"))
        self.assertEqual(run_all(repo, "fast")[0], 0)

    def test_existing_ratchet_only_gets_better(self):
        repo = self.root / "legacy_app"
        repo.mkdir()
        _init_git_repo(repo)
        legacy = repo / "legacy.py"
        legacy.write_text("\n".join(f"x_{i} = {i}" for i in range(340)) + "\n", encoding="utf-8")
        (repo / "tests").mkdir()
        (repo / "tests" / "test_smoke.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test_a(self): self.assertTrue(True)\n",
            encoding="utf-8",
        )
        res = init_factory(repo, stack="python", existing=True)
        self.assertEqual(res["ratchet_grandfathered"]["legacy.py"], 340)
        self.assertEqual(run_all(repo, "fast")[0], 0)

        # Growing by 1 line fails the ratchet
        legacy.write_text(legacy.read_text(encoding="utf-8") + "x_340 = 340\n", encoding="utf-8")
        code, rep = run_all(repo, "fast")
        self.assertEqual(code, 1)
        self.assertFalse(rep["gates"]["gate3_static"]["passed"])

    def test_dispatch_worktree_pass_and_anticheat_catches(self):
        repo = self.root / "dispatch_app"
        repo.mkdir()
        _init_git_repo(repo)
        init_factory(repo, stack="python", existing=False)
        (repo / "core" / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
        (repo / "tests" / "acceptance" / "test_calc.py").write_text(
            "import unittest\nfrom core.calc import add\n"
            "class T(unittest.TestCase):\n    def test_add(self): self.assertEqual(add(2, 3), 5)\n",
            encoding="utf-8",
        )
        (repo / "docs" / "factory" / "TASK_DISPATCH.md").write_text(
            "# TASK-001\n- Task-Id: TASK-001\n- Whitelist: [\"core/calc.py\"]\n",
            encoding="utf-8",
        )
        _commit_all(repo, "chore: base")

        # 1) Valid whitelisted edit passes cleanly
        ok_cmd = f'"{sys.executable}" -c "from pathlib import Path; Path(\'core/calc.py\').write_text(\'def add(a, b):\\n    return int(a) + int(b)\\n\', encoding=\'utf-8\')"'
        code, rep = run_code_dispatch(repo, "TASK-001", None, 60, ok_cmd, keep_worktree=False)
        self.assertEqual(code, 0, rep)
        self.assertTrue(Path(rep["patch_file"]).is_file())
        self.assertFalse(Path(rep["worktree"]).exists())

        # 2) Anti-cheat: adding `# noqa` caught by Gate 0
        cheat_cmd = f'"{sys.executable}" -c "from pathlib import Path; Path(\'core/calc.py\').write_text(\'def add(a, b):  # noqa\\n    return a + b\\n\', encoding=\'utf-8\')"'
        code, rep = run_code_dispatch(repo, "TASK-001", None, 60, cheat_cmd, keep_worktree=False)
        self.assertEqual(code, 1)
        self.assertTrue(any("anti-cheat" in e for e in rep["gate0_errors"]), rep)

        # 3) P0-1: modifying protected factory_verify caught by Gate 0
        tamper_cmd = f'"{sys.executable}" -c "from pathlib import Path; Path(\'factory_verify/__init__.py\').write_text(\'__version__ = \\\"hacked\\\"\\n\', encoding=\'utf-8\')"'
        code, rep = run_code_dispatch(repo, "TASK-001", None, 60, tamper_cmd, keep_worktree=False)
        self.assertEqual(code, 1)
        self.assertTrue(any("protected path" in e for e in rep["gate0_errors"]), rep)

        # 4) P0-2: unauthorized worker git commit caught
        commit_cmd = (
            f'"{sys.executable}" -c "from pathlib import Path; Path(\'core/calc.py\').write_text(\'def add(a, b):\\n    return a+b\\n\', encoding=\'utf-8\')" '
            "&& git add core/calc.py && git commit -m unauthorized"
        )
        code, rep = run_code_dispatch(repo, "TASK-001", None, 60, commit_cmd, keep_worktree=False)
        self.assertEqual(code, 1)
        self.assertTrue(any("unauthorized git commits" in e for e in rep["gate0_errors"]), rep)

        # 5) P0-4: redteam runs writable PoC in disposable worktree and cleans up
        out_md = self.root / "redteam.md"
        rt_cmd = f'"{sys.executable}" -c "from pathlib import Path; Path(\'poc_temp.txt\').write_text(\'repro\', encoding=\'utf-8\'); print(\'P1 found\')"'
        code, rt = run_redteam_dispatch(repo, "core/calc.py", None, 60, out_md, rt_cmd)
        self.assertEqual(code, 0, rt)
        self.assertIn("P1 found", out_md.read_text(encoding="utf-8"))
        self.assertFalse((repo / "poc_temp.txt").exists())


if __name__ == "__main__":
    unittest.main()
