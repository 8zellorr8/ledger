# 0005. Pessimistic row locks in id order

- Status: Accepted
- Date: 2026-12-21

## Context

Many transactions touch the same accounts at once. A marketplace's fee account is touched by every order: a "hot" account. Balances must never be lost or go negative by a race.

## Options

1. **Optimistic locking** (`version` column, retry on conflict). Cheap when conflicts are rare; on a hot account most attempts conflict, and retries multiply the load.
2. **`SERIALIZABLE` isolation with retries.** Correct for any access pattern, but the same retry storm on hot accounts, and failures depend on PostgreSQL's predicate-lock heuristics.
3. **Pessimistic locks:** `SELECT ... FOR UPDATE` on the accounts of the transaction, at READ COMMITTED.

## Decision

Option 3. All accounts of a transaction are locked in one statement, **ordered by id**:

```sql
SELECT ... FROM accounts
WHERE tenant_id = :tenant AND id = ANY(:ids)
ORDER BY id
FOR UPDATE
```

The fixed order prevents deadlocks: two transactions A→B and B→A both lock the smaller id first, so one simply waits for the other.

## Consequences

- Throughput on a single hot account is bounded by one transaction at a time; requests queue instead of failing. The k6 hot-account scenario measures it (stage 5).
- Balance checks happen after the lock, on the current values, so they cannot be invalidated by a concurrent transaction.
