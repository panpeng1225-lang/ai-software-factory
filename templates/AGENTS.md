# AGENTS.md — Repository Constitution

1. **Roles**: Antigravity is Chief Architect & Independent Grader; Codex CLI is a single-point execution worker.
2. **Whitelist Only**: Workers edit **only** files listed in `docs/factory/TASK_DISPATCH.md`. Never commit directly in the worker session.
3. **Protected Paths (Never Touch)**: `factory_verify/`, `docs/factory/factory.toml`, `.frozen_baseline.json`, `tests/acceptance/`, and test runner configs.
4. **No Fake Green**: Never add `skip`/`xfail`/`.only`/`noqa`/`eslint-disable`/`as any`/`except: pass`/`|| true` to bypass failures. On sandbox environment blocks, stop and mark `BLOCKED_ENV`.
5. **Line & Doc Limits**: New code files <= 300 lines (or `factory.toml` threshold); never create ad-hoc Markdown logs. Overwrite `EXECUTION_REPORT.md` only.
6. **Secrets**: Never read, print, or commit plaintext keys, tokens, `.env`, or certificates.
7. **Verification**: Workers run `python -m factory_verify --fast` (stop after 2 consecutive failures and mark `BLOCKED`).
