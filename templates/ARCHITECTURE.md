# ARCHITECTURE.md — Current System Map

> State-only document: always reflects current code. Update in place; never append history (history belongs in Git commits with `Why / Rejected / Risk`).

## Physical Modules
- `contracts/`: Authoritative typed schemas shared across modules and boundaries.
- `core/`: Domain logic (forbidden from importing transport/UI layers).
- `tests/acceptance/`: Architect-owned acceptance tests (written RED before worker dispatch).
- `factory_verify/`: Modular 5-gate verifier driven by `docs/factory/factory.toml`.

## Extension & Circuit-Breaker Policy
- Keep adapters thin; if a module hits the `factory.toml` monkey-patch or churn threshold, run `factory-rebaseline` to add Golden Master tests and extract clean ports.
