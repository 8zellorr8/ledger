# 0009. Layered architecture with ports, repositories and unit of work

- Status: Accepted
- Date: 2026-12-21

## Context

The rules that protect money (zero-sum, overdraft, reversal, idempotency) must be easy to find, test without a database, and change without touching HTTP or SQL. The project is also a portfolio piece: its structure has to be explainable in an interview.

## Options

1. **Feature modules with functions** (`accounts.py` holds router, queries and rules). Least code. Rules, SQL and HTTP end up interleaved, and the domain cannot be unit-tested on its own.
2. **Layers with ports and adapters:** `domain` ← `services` ← `api` / `infrastructure`, wired in `entrypoints`. Services depend on Protocols; repositories and a unit of work implement them.
3. **Full hexagonal / clean architecture** with separate use-case input and output ports per operation and presenters. Many more interfaces than this service needs.

## Decision

Option 2, as described in [coding guidelines](../coding-guidelines.md):

- `domain`: frozen value objects and entities with their rules, no framework imports.
- `services`: one class per group of use cases, depending on `UnitOfWork` and repository Protocols in `services/ports.py`; output views (Pydantic) shared by API responses and event payloads.
- `infrastructure`: SQLAlchemy rows, repositories built on a generic `TenantScopedRepository` (template method for get / list / add), `SqlAlchemyUnitOfWork`.
- `api`: routers and request DTOs; idempotency as an executor that runs a write use case as a command inside one unit of work.
- `entrypoints`: the composition root (`create_app`, CLI, settings).

`import-linter` enforces the direction in CI.

## Consequences

- Domain rules get fast unit tests; HTTP-level tests stay for behavior and contracts.
- Some code is mapping between rows, domain objects and DTOs. It is accepted for a handful of entities.
- Ports are Protocols with one production implementation. The benefit is the enforced dependency direction, not swapping databases.
