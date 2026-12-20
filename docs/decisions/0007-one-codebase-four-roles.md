# 0007. One codebase, four process roles

- Status: Accepted
- Date: 2026-12-21

## Context

The system has four kinds of work: HTTP requests, relaying the outbox, delivering webhooks and periodic jobs. They share the schema and the domain code.

## Options

1. **Microservices**, one repository and database schema each. Network contracts between pieces that change together; far too much for one developer.
2. **One process doing everything.** A slow webhook endpoint would compete with API requests for the same event loop; scaling one part scales all.
3. **One codebase and image, four entry points:** `api`, `relay`, `worker`, `scheduler`.

## Decision

Option 3. One Python package and one Docker image; the compose service picks the command. Code is organized by feature, not by role.

## Consequences

- Each role scales and restarts on its own; `scheduler` runs as exactly one replica.
- A schema migration is deployed once for all roles (migrations run before the restart).
