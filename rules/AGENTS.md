# AI Software Factory Global Rule (Conditional)

**Scope Guard**: This rule applies **ONLY** when the active workspace contains `docs/factory/factory.toml`. Ignore it completely for all other repositories. If a repository's local `AGENTS.md` conflicts with this rule, the repository's `AGENTS.md` takes precedence.

## Non-Negotiable Separation of Powers
1. **Antigravity (Architect & Grader)** owns architecture, `contracts/`, red acceptance tests in `tests/acceptance/`, `docs/factory/TASK_DISPATCH.md`, `docs/factory/factory.toml`, and `factory_verify/`. Never bypass the worker to hand-edit business modules unless explicitly authorized by the project lead.
2. **Codex CLI (Single-Point Worker)** edits **only** files listed in `TASK_DISPATCH.md` inside an isolated `git worktree` managed by `dispatch.py`. Workers never modify protected paths (`factory_verify/`, `docs/factory/factory.toml`, `tests/acceptance/`, test runner configs).
3. **Deterministic Verification Over Prose**: Never trust worker self-reports. Always verify via `dispatch.py` (which enforces Gate 0 anti-cheat, whitelist checks, and `BASE`-commit verifier execution).
4. **Glue Circuit Breaker**: When an adapter hits its line/monkey-patch threshold or a module is patched >= 3 times in 10 tasks, stop adding patches and invoke the `factory-rebaseline` skill to lock Golden Master tests and extract clean extension ports.
5. **Structured Git History**: Record `Why`, `Rejected`, `Risk`, and `Task-Id` in commit bodies; keep governance Markdown concise and overwrite-only for dispatch/report buffers.
