# 0008. Fixed-window rate limit that fails open

- Status: Accepted
- Date: 2026-12-21

## Context

One misbehaving client must not starve the others. The limit is per API key: 600 requests per minute.

## Options

1. **Fixed window** in Redis (`INCR` + `EXPIRE` on `rl:<key>:<minute>`). One round trip; allows up to 2× bursts at window edges.
2. **Sliding window or token bucket** (Lua script). Smoother, more code.
3. **In-process counters.** Wrong as soon as there is more than one `api` replica.

## Decision

Option 1. Over the limit the API answers 429 `rate_limited` with `Retry-After`. **If Redis is unavailable, requests pass (fail-open)** and a warning is logged and counted.

## Consequences

- Redis is not on the path that protects money: losing it degrades protection, not correctness or availability.
- Edge bursts are acceptable for this purpose; upgrade to a token bucket if real abuse shows up.
