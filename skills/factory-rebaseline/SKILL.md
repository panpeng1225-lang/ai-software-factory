---
name: factory-rebaseline
description: Rescue a chaotic/degraded AI-edited repository (Route B clean restart) OR execute a planned glue-circuit-breaker refactor (unfreezing core to extract clean plugin/profile ports) using a safe 6-step surgical procedure with data/secret audits and Golden Master tests. Use whenever the user says "用武器包，来抢救这个项目", "用武器包重构" (or "用武器库，来抢救这个项目" / "用武器库重构"), or asks to rescue/rebaseline an existing messy repo.
---

# Factory Rebaseline (Legacy Rescue & Circuit-Breaker Refactor)

Use this skill in two scenarios that share the same safety protocol:
- **Entry A — Legacy Rescue**: An existing repo has doc sprawl, broken tests, heavy mocks, or uncontrolled AI edits.
- **Entry B — Circuit-Breaker Refactor**: A healthy factory repo hit a glue threshold (file size / >= 3 monkey-patches / >= 3 churn fixes in 10 tasks / multi-profile expansion) and needs clean architectural extraction.

## 6-Step Surgical Procedure

### Step 0: Anchor Baseline & Choose Strategy
- **Entry A (Rescue)**: Use smoke tests + `git bisect` (or verified release archives) to locate the last known-good baseline. Present a clear 3-way recommendation to the project lead:
  1. **Rollback to Verified Tag** (when a clean stable release exists and drift is severe)
  2. **In-Place Stabilization** (when no clean tag exists — freeze current `HEAD` + add Golden Master tests)
  3. **Clean Room Rewrite** (only if core architecture is unsalvageable and scope is small)
- **Entry B (Circuit-Breaker Refactor)**: Tag the current working production baseline (`vX-stable`) and default to **in-place Strangler Fig migration on main** (avoid dual long-lived branches unless genuinely incompatible).

### Step 1: Secret Scan & Cold Archive
- Scan repository history for leaked credentials/keys (e.g., `gitleaks` or regex scan over `git log`). If any secret ever entered git history, alert the project lead to **rotate it immediately** before pushing/archiving.
- Archive the chaotic/pre-refactor state to a cold branch `archive/abandoned-YYYYMMDD` (never merged back) and isolate live runtime folders/credentials outside the repo (never print plaintext secrets).

### Step 2: Data Compatibility Audit & Salvage List (P0-5)
- Back up all live runtime databases, state files, and configs.
- Diff every schema, config, and storage-path change introduced since the target baseline; explicitly decide downgrade migration vs. forward-compatibility shim so rollback never crashes on newer data.
- List all valid post-baseline features/fixes in a **Salvage Queue** to re-apply cleanly as atomic tasks.

### Step 3: Lossless Knowledge Extraction Before Doc Cleanup
- Before deleting sprawling markdown logs, extract durable business rules and external black-box quirks into:
  - Executable acceptance tests under `tests/acceptance/`, and
  - At most 1 read-only `docs/CORE_REFERENCE.md` (<= 150 lines, explicitly noting full originals live in `archive/`).

### Step 4: Golden Master Tests + Existing-Repo Foundation
- **Critical before unfreezing or refactoring core**: Write **Golden Master (characterization) tests** locking exact current behavior of critical user flows.
- Run the scaffolder in `--existing` mode (automatically creates `factory.toml` with `ratchet_max_lines` grandfather entries for currently oversized legacy files so they can only shrink, never grow):
  ```bash
  python "<PLUGIN_ROOT>/scripts/init_factory.py" --existing --repo "<REPO_ROOT>" --stack "<python|node|go>"
  ```
- Verify `python -m factory_verify --fast` passes (`exit 0`).

### Step 5: Incremental Extraction & Exit Criteria
- For Entry B (Refactor): Extract clean extension ports / registries → migrate callers one atomic task at a time → verify Golden Master tests stay green → delete obsolete monkey-patches → refresh frozen baseline.
- **Exit Criteria** (before returning to routine `factory-dispatch`):
  1. `factory_verify --full` passes with exit code `0`;
  2. Core end-to-end user path verified on real hardware/environment;
  3. Salvage Queue cleared or formally scheduled.
