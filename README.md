# Ledger

Double-entry ledger API for fintech applications. A marketplace, shop or delivery service records its users' money through Ledger: multi-leg transactions, holds, reversals, and webhooks for every change. Ledger never moves real money; it keeps an exact, append-only record of who holds how much and why.

> **Status:** design complete, implementation of stage 1 starting. See [milestones](https://github.com/8zellorr8/ledger/milestones).

## Guarantees

| Guarantee | How | Decision |
|---|---|---|
| Entries of a transaction sum to zero per currency | validation + deferred DB constraint trigger | [ADR 0002](docs/decisions/0002-append-only-ledger.md) |
| Posted history is never edited | app DB role has no UPDATE/DELETE; corrections are reversals | [ADR 0002](docs/decisions/0002-append-only-ledger.md) |
| No lost or doubled money under concurrency | row locks in id order | [ADR 0005](docs/decisions/0005-pessimistic-row-locking.md) |
| A retried request has one effect | `Idempotency-Key` inserted in the same transaction | [ADR 0004](docs/decisions/0004-idempotency-semantics.md) |
| Every committed change produces exactly one event, delivered at least once | transactional outbox, RabbitMQ, safety-net re-publish | [ADR 0006](docs/decisions/0006-outbox-and-rabbitmq.md) |
| Tenants are isolated | every query scoped by tenant; foreign objects are 404 | [errors](docs/errors.md) |

## Architecture

```mermaid
flowchart LR
    client([Client app]) --> api[api · FastAPI]
    api --> pg[(PostgreSQL)]
    relay[relay] --> pg
    relay --> mq[[RabbitMQ]]
    mq --> worker[worker]
    worker --> hook([Client webhook])
    scheduler[scheduler] --> pg
```

Details, data model and sequence diagrams: [docs/architecture.md](docs/architecture.md).

## Documentation

- [API contract (OpenAPI 3.1)](api/openapi.yaml)
- [Error codes](docs/errors.md) · [Events and webhook contract](docs/events.md)
- [Architecture decision records](docs/decisions/) · [Coding guidelines](docs/coding-guidelines.md) · [API guidelines](docs/api-guidelines.md) · [Contributing](CONTRIBUTING.md)
- [Design spec](docs/superpowers/specs/2026-12-21-ledger-design.md) and [stage 1 plan](docs/superpowers/plans/2026-12-21-stage-1-core.md) (Russian)

## Stack

Python 3.14 · FastAPI · SQLAlchemy 2 (async) · PostgreSQL 17 · Alembic · RabbitMQ · Redis · pytest · Docker Compose · GitHub Actions · k6 · Prometheus + Grafana

## Running locally

Available after stage 1 task 1.

## License

[MIT](LICENSE)
