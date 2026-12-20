# Contributing

## Setup

```bash
uv sync
uv tool install pre-commit && pre-commit install
docker compose up -d postgres
uv run pytest
```

Before you push, run the same checks as CI:

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy src tests && uv run lint-imports && uv run pytest --cov=ledger --cov-fail-under=85
```

## Adding a feature

Work from the outside in: the contract first, the code last. Each step names the file it touches and the rule it follows.

1. **Contract.** Add or change the operation in `api/openapi.yaml`, with `x-stage`. Follow [API guidelines](docs/api-guidelines.md); v1 changes are additive only.
2. **Catalogs.** New error codes go into `docs/errors.md` and new events into `docs/events.md`, each with the HTTP status, and whether the error is stored under the idempotency key.
3. **Decision.** If the feature changes or adds an architectural decision, write an ADR in `docs/decisions/`.
4. **Domain** (`src/ledger/domain/`). Add value objects, entity methods and rules, plus the new codes in `ERROR_TITLES` and the new members of `EventType`. Unit tests go in `tests/unit/`. No framework imports.
5. **Ports** (`src/ledger/services/ports.py`). Add the repository methods the use case needs, as a Protocol.
6. **Service** (`src/ledger/services/`). Write one method per use case. It takes `ctx: RequestContext`, calls entities and repositories, and announces changes with `uow.record(event, ctx=ctx)`. It never commits.
7. **Persistence** (`src/ledger/infrastructure/`):
   - an Alembic migration;
   - the `*Row` model;
   - the repository method;
   - constraint violations translated into domain errors.
   
   SQL lives only here.
8. **View** (`src/ledger/services/views.py`). Add the output model. The same view is the API response and the event `data`.
9. **Router** (`src/ledger/api/routers/`). Write a thin handler: DTO in, then a service call (wrapped in `IdempotentExecutor` for writes), then a view out. Set `operation_id` and `status_code` from the contract.
10. **Integration tests** (`tests/integration/`). Use the builders from `builders.py`. Cover at least:
    - the success path;
    - each new error code;
    - tenant isolation (another tenant gets 404);
    - the event written to the outbox;
    - concurrency, if the feature changes balances.
11. **Docs.** Update README if a guarantee changed.

A pull request is ready when every box in the [PR template](.github/pull_request_template.md) is ticked.

## Rules

- [Coding guidelines](docs/coding-guidelines.md): layers, SOLID, patterns, clean code. Review enforces them.
- Branches are named `<type>/<short-name>` (`feat/holds`, `fix/reversal-race`). Commits follow Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`) and reference the issue (`#12`).
- One pull request per issue or plan stage. CI must be green before merge.
