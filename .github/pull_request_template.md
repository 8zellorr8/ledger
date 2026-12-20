## What

<!-- One or two sentences. Link the issue: Closes #N -->

## Why

<!-- The problem this solves, or the plan task it implements. -->

## How it was verified

- [ ] `uv run ruff check . && uv run ruff format --check .`
- [ ] `uv run mypy src tests`
- [ ] `uv run pytest` (coverage ≥ 85%)
- [ ] `api/openapi.yaml` and `docs/errors.md` / `docs/events.md` updated if the API changed
- [ ] Follows [coding guidelines](../docs/coding-guidelines.md): layers, naming, no SQL outside repositories
- [ ] ADR added if a decision changed

## Risks

<!-- What could break: money correctness, concurrency, migrations, API compatibility. "None" is a valid answer. -->
