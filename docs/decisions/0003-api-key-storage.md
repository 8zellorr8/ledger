# 0003. API keys stored as SHA-256 with a lookup prefix

- Status: Accepted
- Date: 2026-12-21

## Context

Every request authenticates with an API key. A leaked database must not leak usable keys, and the lookup runs on every request.

## Options

1. **Plain text.** A database leak is a full compromise. Rejected.
2. **bcrypt / argon2.** Built for low-entropy passwords; deliberately slow (tens of ms per request) and needs a scan or a separate identifier to find the row.
3. **SHA-256 of a high-entropy key, found by a public prefix.**

## Decision

Option 3. Keys look like `lk_<prefix>_<secret>`: `prefix` is 8 hex characters (stored in clear, unique, indexed), `secret` is `secrets.token_urlsafe(32)` (256 bits). The database stores `sha256(full key)`; verification uses `hmac.compare_digest`. The key is shown once, at creation.

## Consequences

- Brute force over 256 bits is infeasible, so a fast hash is enough; slowness would only cost latency.
- Keys are revoked by `revoked_at`; any failure (missing, malformed, unknown, revoked) is the same 401, so the response does not tell which part was wrong.
