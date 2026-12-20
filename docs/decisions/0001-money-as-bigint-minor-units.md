# 0001. Money as BIGINT minor units

- Status: Accepted
- Date: 2026-12-21

## Context

Amounts must add up exactly: a ledger whose balances drift by a fraction of a tiyn is wrong. The API serves several currencies.

## Options

1. **`float` / `double precision`.** Binary floating point cannot represent 0.1 exactly, so sums drift. Rejected.
2. **`NUMERIC(p, s)` with decimals in the API.** Exact, but every layer (JSON, Python, SQL) has to agree on scale and rounding, and JSON numbers with decimals are parsed as floats by many clients.
3. **`BIGINT` in minor units (1 KZT = 100 tiyn).** Exact, fast, and the same integer at every layer. The client converts for display.

## Decision

Option 3. The API takes amounts as strict JSON integers (`StrictInt`; `10.5` and `"100"` are rejected with 422) with `0 < |amount| ≤ 10^15`. The cap keeps any sum of up to 100 entries far below the BIGINT limit (9.2 × 10^18).

## Consequences

- No rounding anywhere in the service. Currencies with three minor digits (KWD) still fit; the client knows the exponent.
- No currency exchange (a non-goal); a transaction must balance per currency.
