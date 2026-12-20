# Architecture decision records

One file per decision: context, the options considered, the decision and its consequences. A record is never rewritten; a changed decision gets a new record that supersedes the old one.

| # | Decision | Status |
|---|---|---|
| [0001](0001-money-as-bigint-minor-units.md) | Money as BIGINT minor units | Accepted |
| [0002](0002-append-only-ledger.md) | Append-only ledger enforced by the database | Accepted |
| [0003](0003-api-key-storage.md) | API keys stored as SHA-256 with a lookup prefix | Accepted |
| [0004](0004-idempotency-semantics.md) | Idempotency: key inserted first, business rejections stored | Accepted |
| [0005](0005-pessimistic-row-locking.md) | Pessimistic row locks in id order | Accepted |
| [0006](0006-outbox-and-rabbitmq.md) | Transactional outbox, RabbitMQ as transport only | Accepted |
| [0007](0007-one-codebase-four-roles.md) | One codebase, four process roles | Accepted |
| [0008](0008-rate-limit-fail-open.md) | Fixed-window rate limit that fails open | Accepted |
| [0009](0009-layered-architecture.md) | Layered architecture with ports, repositories and unit of work | Accepted |
