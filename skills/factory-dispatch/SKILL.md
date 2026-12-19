---
name: factory-dispatch
description: Dispatch an atomic coding task to Codex-A or a disposable-worktree red-team audit to Codex-B using the deterministic dispatch.py harness, enforcing BASE-commit verifier integrity, Gate 0 anti-cheat, whitelist isolation, and max-1 auto-retry safety valve. Use whenever implementing a feature/fix, running a pre-release red-team review, or when the user says "用武器包派活" / "用武器包验收" / "用武器包红队审查" in a factory-governed repository.
---

# Factory Dispatch (Coding & Red-Team Execution)

Never delegate deterministic checks (whitelist diff, anti-cheat, BASE verifier execution, worktree cleanup) to prose. Always drive execution through `<PLUGIN_ROOT>/scripts/dispatch.py`.

## Mode A: Atomic Coding Task (Codex-A)

1. **Align & Write Red Acceptance Test First (P0-3)**:
   - For non-trivial behavior, write or update the failing acceptance test under protected `tests/acceptance/` and verify it fails (`RED`).
   - Update `contracts/` if new cross-boundary types are required.
   - Commit the contracts + red acceptance test (or stage a clean `BASE` commit) so `git status --porcelain` is **completely clean** before dispatch.
2. **Overwrite `docs/factory/TASK_DISPATCH.md`** (never append):
   - Set `Task-Id`, exact `Whitelist` (`<= max_files` from `factory.toml`; if a cross-cutting task genuinely needs more, set explicit `Override-Max-Files` with justification).
   - State exact contract requirements, protected paths, and stop rule (`stop and mark BLOCKED if --fast fails twice; mark BLOCKED_ENV on sandbox environment errors without editing tests`).
3. **Run Deterministic Harness**:
   ```bash
   python "<PLUGIN_ROOT>/scripts/dispatch.py" --mode code --repo "<REPO_ROOT>" --task-id "TASK-XXX" --model "<MODEL>" --timeout 600
   ```
   `dispatch.py` automatically:
   - Verifies clean working tree and `codex exec` CLI capability
   - Creates an isolated `git worktree` at `BASE`
   - Runs `codex exec --full-auto --ephemeral` with hard timeout
   - Enforces `BASE..HEAD` has zero unauthorized commits
   - Verifies **every** modified, untracked, and ignored file against `Whitelist`
   - Runs **Gate 0 Anti-Cheat** (protected paths untouched, no new `skip`/`xfail`/`.only`/`type: ignore`/`noqa`/`eslint-disable`/`as any`/`except: pass`/`|| true`, test count non-regression)
   - Runs `factory_verify --fast` loaded strictly from `BASE` commit (immune to tampering)
   - Records metrics (`first_pass`, `reject_count`, `anti_cheat_catches`, `duration_sec`) to `.factory_metrics.jsonl`
4. **Safety Valve & Review**:
   - **If `dispatch.py` fails on a small clear defect** (and `attempt == 1`): discard the failed worktree, append a `## Previous Failure` section to `TASK_DISPATCH.md`, and run **at most 1 retry**.
   - **Stop and ask the project lead immediately** on: whitelist conflict, `BLOCKED_ENV`, requirements ambiguity, or 2nd consecutive failure.
   - **If `dispatch.py` passes**: review the patch/diff, apply cleanly to main worktree, run `python -m factory_verify --full` in the real environment, commit with structured `Why / Rejected / Risk / Task-Id`, and reset `TASK_DISPATCH.md` to Idle.

## Mode B: Isolated Red-Team Audit (Codex-B)

Before major releases or risky concurrency/security changes, run Codex-B in a **disposable writable `git worktree`** (so it can execute real disk/SQLite/subprocess PoCs without contaminating the main repo):

```bash
python "<PLUGIN_ROOT>/scripts/dispatch.py" --mode redteam --repo "<REPO_ROOT>" --focus "<target modules / risk areas>" --timeout 600
```

`dispatch.py` captures the red-team report and unconditionally destroys the disposable worktree afterward. Triage findings into P0/P1/P2 with the project lead before opening fix tasks.
