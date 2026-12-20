# 0004. Idempotency: key inserted first, business rejections stored

- Status: Accepted
- Date: 2026-12-21

## Context

Clients retry on timeouts. A retried transfer must not post twice, and two copies of one request arriving at the same moment must produce one result.

## Decision

- `Idempotency-Key` is required on every POST; keys are scoped per tenant and kept 24 h.
- The request fingerprint is `sha256` of method, path and canonical JSON body.
- **The key is inserted first, in the same transaction as the operation** (`INSERT ... ON CONFLICT DO NOTHING`). A concurrent request with the same key blocks on the unique index until the first commits or rolls back, then reads the stored response. The response is written to the key row before commit.
- Same key, same fingerprint → the stored response with `Idempotent-Replayed: true`. Same key, different fingerprint → 422 `idempotency_key_reused`.
- What is stored:

| Outcome | Stored | Why |
|---|---|---|
| 2xx | yes, in the operation's transaction | the effect happened |
| 409 business rejection | yes, in a second short transaction after rollback | the answer must not change on retry, as with Stripe |
| 400, 401, 404, 422 | no | the operation never started; the client may fix the request and reuse the key |
| 5xx | no | everything rolled back; a retry is safe |

## Options considered

- **Insert the key at the end of the operation.** Two concurrent copies would both lock accounts and do the work; the second fails on the unique index and rolls back. Correct, but wastes locks under retries.
- **Redis lock.** A second system that can disagree with the database. Rejected: the key must commit or roll back with the money.

## Consequences

- A stored 409 is returned even after the balance is topped up; the client must use a new key for a new attempt.
- The idempotency table grows with traffic; the scheduler purges rows older than 24 h (stage 2).
