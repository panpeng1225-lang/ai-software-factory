# AI Software Factory (Antigravity Plugin v2.0)

Cross-platform (Windows & macOS) reusable software factory plugin for **Antigravity (Chief Architect & Independent Grader) × Codex CLI (Single-Point Worker & Isolated Red-Team)**.

## Install on Another Machine (macOS / Windows)

```bash
git clone https://github.com/panpeng1225-lang/ai-software-factory.git ~/.gemini/config/plugins/ai-software-factory
```

Update anytime with:

```bash
git -C ~/.gemini/config/plugins/ai-software-factory pull
```

## Components

- `rules/AGENTS.md`: Conditional global rule (active **only** when the workspace contains `docs/factory/factory.toml`; repo-local `AGENTS.md` always takes precedence).
- `skills/factory-bootstrap`: Day-1 project scaffolding (`init_factory.py --new`).
- `skills/factory-dispatch`: Non-interactive coding & isolated red-team dispatch (`dispatch.py`).
- `skills/factory-rebaseline`: 6-step legacy project rescue & glue circuit-breaker refactoring (`init_factory.py --existing`).
- `scripts/init_factory.py`, `scripts/dispatch.py`, `scripts/factory_verify/`: Zero-dependency Python 3.10+ deterministic harnesses.
- `templates/`: Starter configs (`factory.toml`, `AGENTS.md`, `ARCHITECTURE.md`, `TASK_DISPATCH.md`, `EXECUTION_REPORT.md`, `.gitattributes`, `pre-commit-hook.sh`).
