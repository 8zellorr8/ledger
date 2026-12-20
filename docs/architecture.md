# Architecture

Ledger is a multi-tenant double-entry ledger API. Client applications (shops, marketplaces, delivery services) record money movements of their own users through it. The service never moves real money; it keeps an exact, append-only record of who holds how much and why.

- API contract: [`api/openapi.yaml`](../api/openapi.yaml)
- Error codes: [`docs/errors.md`](errors.md) · Events: [`docs/events.md`](events.md)
- Decisions: [`docs/decisions/`](decisions/) · Code structure and rules: [`docs/coding-guidelines.md`](coding-guidelines.md)
- Full design (Russian): [`docs/superpowers/specs/2026-12-21-ledger-design.md`](superpowers/specs/2026-12-21-ledger-design.md)

## Components

One codebase and one Docker image, started in four roles.

```mermaid
flowchart LR
    client([Client app]) -- HTTPS + API key --> caddy[Caddy<br/>TLS]
    caddy --> api[api<br/>FastAPI]
    api -- one DB transaction:<br/>entries + balances +<br/>idempotency + outbox --> pg[(PostgreSQL 17<br/>source of truth)]
    api -- rate limit --> redis[(Redis)]
    relay[relay] -- poll outbox<br/>SKIP LOCKED --> pg
    relay -- publish with confirms --> mq[[RabbitMQ]]
    mq -- events / deliveries --> worker[worker]
    worker -- delivery rows --> pg
    worker -- signed POST --> hook([Client webhook URL])
    scheduler[scheduler] -- expire holds<br/>reconcile<br/>re-publish stuck deliveries<br/>purge idempotency keys --> pg
    scheduler -- re-publish --> mq
    prom[Prometheus] -. scrape /metrics .-> api & relay & worker & scheduler
    prom --> grafana[Grafana]
```

| Role | Responsibility | Scales by |
|---|---|---|
| `api` | HTTP API; every write is one DB transaction | more replicas |
| `relay` | `outbox` → RabbitMQ, at-least-once | one is enough; `SKIP LOCKED` allows more |
| `worker` | fan-out events to endpoints, deliver webhooks, retries | more replicas |
| `scheduler` | periodic jobs | exactly one |

**Rule:** PostgreSQL is the source of truth; RabbitMQ is transport only. Any lost broker message is rebuilt from `outbox` or `webhook_deliveries`, so a crash delays delivery but never loses it ([ADR 0006](decisions/0006-outbox-and-rabbitmq.md)).

## Data model

Money is `BIGINT` in minor units. Rows in `transactions` and `entries` are never updated or deleted.

```mermaid
erDiagram
    tenants ||--o{ api_keys : has
    tenants ||--o{ accounts : owns
    tenants ||--o{ transactions : owns
    tenants ||--o{ holds : owns
    tenants ||--o{ webhook_endpoints : owns
    tenants ||--o{ outbox : emits
    transactions ||--|{ entries : "2..100, sum = 0 per currency"
    accounts ||--o{ entries : "posted to"
    accounts ||--o{ holds : "reserved on"
    holds |o--o| transactions : "captured as"
    transactions |o--o| transactions : "reversed by"
    outbox ||--o{ webhook_deliveries : "fanned out to"
    webhook_endpoints ||--o{ webhook_deliveries : receives

    accounts {
        uuid id PK
        uuid tenant_id FK
        text external_ref "unique per tenant"
        char3 currency
        bool allow_negative
        bigint posted_balance
        bigint held_amount
        uuid created_by_key_id "audit, nullable"
    }
    transactions {
        uuid id PK
        text kind "transfer | hold_capture | reversal"
        uuid reverses_id "unique"
        uuid hold_id
        uuid created_by_key_id "audit, nullable"
    }
    entries {
        bigserial id PK
        uuid transaction_id FK
        uuid account_id FK
        bigint amount "signed, non-zero"
        char3 currency "must match account"
    }
    holds {
        uuid id PK
        uuid account_id FK
        bigint amount
        bigint captured_amount
        text status "pending | captured | voided | expired"
        timestamptz expires_at
    }
    idempotency_keys {
        uuid tenant_id PK
        text key PK
        text request_hash
        int response_status
        jsonb response_body
    }
    outbox {
        bigserial id PK
        uuid event_id "unique"
        text event_type
        jsonb payload
        timestamptz published_at
        text request_id "correlation"
    }
    webhook_endpoints {
        uuid id PK
        text url
        text secret
        text_array event_types
        bool active
    }
    webhook_deliveries {
        uuid id PK
        uuid event_id
        uuid endpoint_id
        text status "pending | succeeded | dead"
        int attempts
        timestamptz next_attempt_at
    }
```

Invariants enforced by the database as well as the code ([ADR 0002](decisions/0002-append-only-ledger.md)):

- the entries of a transaction sum to zero per currency: a deferred constraint trigger checks it at commit;
- an entry's currency equals its account's currency: a composite FK on `(account_id, tenant_id, currency)`;
- `allow_negative OR posted_balance - held_amount >= 0`: a CHECK constraint;
- the app role has only `SELECT, INSERT` on `transactions` and `entries`.

`available = posted_balance - held_amount`. Money enters the system only through a tenant account with `allow_negative = true`, for example "cash / outside world".

## Flow 1 — posting a transaction

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as api
    participant DB as PostgreSQL
    C->>A: POST /v1/transactions<br/>Idempotency-Key: K
    A->>A: validate: 2..100 entries, sum = 0 per currency
    A->>DB: BEGIN
    A->>DB: INSERT idempotency_keys (K, hash) ON CONFLICT DO NOTHING
    A->>DB: SELECT accounts WHERE id = ANY(ids) ORDER BY id FOR UPDATE
    Note over A,DB: locks taken in id order → no deadlocks
    A->>A: check currency and available balance
    A->>DB: INSERT transactions, entries
    A->>DB: UPDATE accounts SET posted_balance = posted_balance + delta
    A->>A: uow.record(transaction.posted)
    A->>DB: UPDATE idempotency_keys SET response
    A->>DB: uow.commit: INSERT outbox rows for recorded events, then COMMIT
    Note over A,DB: the deferred zero-sum trigger runs at COMMIT
    A-->>C: 201 Transaction + X-Request-Id
```

On a business rejection (409, for example insufficient funds) the transaction rolls back. A short second transaction then stores the 409 under the same key, so a retry returns the same answer even if the balance changes later ([ADR 0004](decisions/0004-idempotency-semantics.md)).

## Flow 2 — the same key, twice at once

```mermaid
sequenceDiagram
    autonumber
    participant C1 as Request 1
    participant C2 as Request 2 (same key)
    participant DB as PostgreSQL
    C1->>DB: INSERT idempotency_keys (K) — inserted
    C2->>DB: INSERT idempotency_keys (K) — waits on unique index
    C1->>DB: ...operation..., store response, COMMIT
    DB-->>C2: conflict → DO NOTHING
    C2->>DB: SELECT stored row
    alt same request hash
        DB-->>C2: stored 201 + Idempotent-Replayed: true
    else different body
        DB-->>C2: 422 idempotency_key_reused
    end
```

## Flow 3 — hold and capture (marketplace order)

```mermaid
sequenceDiagram
    autonumber
    participant M as Marketplace
    participant A as api
    participant DB as PostgreSQL
    participant S as scheduler
    M->>A: POST /v1/holds {buyer, 1000, expires_at}
    A->>DB: lock buyer, available ≥ 1000, held_amount += 1000
    A-->>M: 201 Hold (pending)
    alt order delivered
        M->>A: POST /v1/holds/{id}/capture<br/>{amount 1000, seller +950, fee +50}
        A->>DB: lock accounts, now() < expires_at
        A->>DB: transaction hold_capture: buyer −1000, seller +950, fee +50
        A->>DB: held_amount −= remaining, status captured
        A-->>M: 201 Transaction
    else order cancelled
        M->>A: POST /v1/holds/{id}/void
        A->>DB: held_amount −= remaining, status voided
    else nobody acts
        S->>DB: every 30 s: pending and expires_at < now() → expired
    end
```

A partial capture closes the hold and releases the rest.

## Flow 4 — event to webhook

```mermaid
sequenceDiagram
    autonumber
    participant DB as PostgreSQL
    participant R as relay
    participant MQ as RabbitMQ
    participant W as worker
    participant H as Client webhook
    participant S as scheduler
    R->>DB: SELECT outbox WHERE published_at IS NULL FOR UPDATE SKIP LOCKED
    R->>MQ: publish (wait for confirm)
    R->>DB: SET published_at = now()
    Note over R: crash before SET → published again (at-least-once)
    MQ->>W: event
    W->>DB: INSERT webhook_deliveries per endpoint (unique event+endpoint)
    W->>MQ: publish delivery
    MQ->>W: delivery
    W->>DB: attempts += 1, next_attempt_at
    W->>H: POST, Ledger-Signature: t=…,v1=HMAC-SHA256
    alt 2xx
        W->>DB: status succeeded
    else error or timeout
        W->>MQ: delayed retry: 10 s, 1 m, 5 m, 30 m, 2 h, 6 h
        Note over W,MQ: after 7 attempts → DLQ, status dead
    end
    S->>DB: every 30 s: pending and next_attempt_at < now() − 2 min
    S->>MQ: re-publish (safety net for lost messages)
```

Receivers must drop duplicates by `Ledger-Event-Id`. Webhook URLs are resolved and checked against private, loopback and link-local ranges before every request (SSRF guard).

## Stages

| Stage | Adds | Milestone |
|---|---|---|
| 1 | api role, tenants, accounts, transactions, reversal, idempotency, CI | Stage 1 - Core |
| 2 | holds, scheduler role | Stage 2 - Holds |
| 3 | relay and worker roles, RabbitMQ, webhooks | Stage 3 - Events & webhooks |
| 4 | reconciliation, rate limits, metrics, Grafana | Stage 4 - Reliability |
| 5 | VPS, Caddy, CD, k6, demo scripts | Stage 5 - Production |
