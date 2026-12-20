# 0002. Append-only ledger enforced by the database

- Status: Accepted
- Date: 2026-12-21

## Context

The ledger's history is the product. A bug in application code must not be able to edit or delete a posted entry or leave an unbalanced transaction behind.

## Options

1. **Code only.** Validate in Python and trust it. One missed path breaks the invariant silently.
2. **Code plus database guarantees.** The same rules are also enforced by PostgreSQL, so a bug fails loudly at commit.

## Decision

Option 2, defense in depth:

- **Immutability by privileges.** The application role `ledger_app` gets only `SELECT, INSERT` on `transactions` and `entries`. Migrations run as the owner. Corrections are reversal transactions.
- **Zero-sum at commit.** A deferred constraint trigger on `entries` raises `unbalanced transaction` if the entries of a transaction do not sum to zero per currency. It is deferred so that all entries of the transaction can be inserted first.
- **Currency match.** `entries (account_id, tenant_id, currency)` references `accounts (id, tenant_id, currency)`, so an entry cannot have another currency or another tenant than its account.
- **No overdraft.** `CHECK (allow_negative OR posted_balance - held_amount >= 0)` on `accounts`.

## Consequences

- `SELECT ... FOR UPDATE` on `transactions` is impossible for the app role (it needs UPDATE privilege), so races on reversal are settled by the unique constraint on `reverses_id`.
- Tests clean up with `TRUNCATE` as the owner role.
- `posted_balance` is a cached sum; reconciliation (stage 4) verifies it against the entries.
