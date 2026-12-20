# 0006. Transactional outbox, RabbitMQ as transport only

- Status: Accepted
- Date: 2026-12-21

## Context

Clients learn about changes through webhooks. An event must be sent if and only if its change was committed, and a crash at any moment must not lose it.

## Options

1. **Publish to the broker inside the request.** The publish and the commit can disagree: an event without a change, or a change without an event. Rejected.
2. **Outbox + PostgreSQL-only worker** (`FOR UPDATE SKIP LOCKED`, retries in tables). Fewest moving parts.
3. **Outbox → RabbitMQ → workers.** Delayed retries and a dead-letter queue built in, more consumers can be added later.
4. **Kafka + Debezium (CDC).** Too heavy for one service run by one person.

## Decision

Option 3, with PostgreSQL as the source of truth:

- The event row is written to `outbox` in the same transaction as the change.
- `relay` publishes unpublished rows with publisher confirms, then sets `published_at`. A crash between the two publishes again: **at-least-once**.
- `worker` creates one `webhook_deliveries` row per endpoint (unique per event and endpoint) before publishing the delivery, and updates `attempts` and `next_attempt_at` before each retry.
- Retries use per-delay queues with message TTL that dead-letter back: 10 s, 1 min, 5 min, 30 min, 2 h, 6 h. After 7 attempts the message goes to `webhook.dlq` and the row becomes `dead`.
- **Safety net:** the scheduler re-publishes `pending` deliveries whose `next_attempt_at` is more than 2 minutes overdue. This covers a lost broker message, a worker crash between insert and publish, and a broker restart.

## Consequences

- Receivers must deduplicate by `Ledger-Event-Id`.
- Option 2 would have worked. RabbitMQ is chosen because DLQ and delayed retries come built in and fan-out to more consumers stays cheap; this is also the honest interview answer to "why not just Postgres".
