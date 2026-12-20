---
name: factory-bootstrap
description: Bootstrap a new software project on Day 1 with the AI Software Factory foundation (4-doc governance, contracts/, factory.toml, modular factory_verify/ gates, .gitattributes, and pre-commit hook). Use when starting a brand-new repository or when the user says "用武器包，来做这个***项目", "用武器包起盘" (or the same phrases with "武器库" instead of "武器包", e.g. "用武器库，来做这个***项目", "用武器库起盘"), or asks to set up the software factory in a clean project.
---

# Factory Bootstrap (Day-1 Project Setup)

Use this skill to establish a clean, anti-sprawl software factory foundation **before writing business code**.

## Procedure

1. **Locate Plugin Root**: Resolve the directory containing this skill's plugin (`<PLUGIN_ROOT> = Path(__file__).parents[2]`, normally `~/.gemini/config/plugins/ai-software-factory`).
2. **Clarify Stack & Boundaries (1 concise turn)**: Confirm with the project lead:
   - Primary stack (`python`, `node`, or `go`)
   - Top-level physical modules (e.g., `core/`, `contracts/`, `server/`, `web/`) and forbidden import directions
   - Default test commands for `--fast` and `--full`
3. **Run Deterministic Scaffolder**:
   ```bash
   python "<PLUGIN_ROOT>/scripts/init_factory.py" --new --repo "<REPO_ROOT>" --stack "<python|node|go>"
   ```
   This installs:
   - `AGENTS.md`, `ARCHITECTURE.md`, `docs/factory/factory.toml`, `docs/factory/TASK_DISPATCH.md`, `docs/factory/EXECUTION_REPORT.md`
   - `factory_verify/` (modular 5-gate verification package)
   - `contracts/`, `tests/acceptance/`, `.gitattributes`, and optional `.git/hooks/pre-commit`
4. **Customize `docs/factory/factory.toml` & `ARCHITECTURE.md`**:
   - Set `[boundaries]` forbidden import rules, `[limits]` line thresholds, `[encoding]` UTF-8 defaults and OS script exceptions, and `[tests]` `fast_cmd` / `full_cmd`.
   - Define the initial v1 typed schemas in `contracts/`.
5. **Prove Foundation Green**:
   ```bash
   python -m factory_verify --fast
   ```
   Do **not** dispatch business feature tasks until all gates pass with exit code `0`.
6. **Commit Initial Foundation**: Commit with structured `Why / Rejected / Risk / Task-Id: BOOTSTRAP` message.
