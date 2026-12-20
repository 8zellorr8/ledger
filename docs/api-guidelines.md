# API design guidelines

Conventions every endpoint follows, so that the hundredth endpoint looks like the first. `api/openapi.yaml` is the contract; this page is the rulebook for changing it.

## Resources and URLs

- Plural nouns, kebab-case: `/v1/accounts`, `/v1/webhook-endpoints`.
- Nested only for ownership that cannot exist on its own: `/v1/accounts/{account_id}/entries`.
- Actions that are not CRUD are sub-resources with a verb: `/v1/transactions/{id}/reverse`, `/v1/holds/{id}/capture`. Always `POST`.
- Path parameters are named `<resource>_id`.

## Methods and status codes

| Operation | Method | Success |
|---|---|---|
| Create | `POST /v1/<resources>` | 201 with the created object |
| Action | `POST /v1/<resources>/{id}/<verb>` | 201 if it creates an object (a transaction), 200 if it changes one (void), 202 if work is scheduled (retry) |
| Read one | `GET /v1/<resources>/{id}` | 200 |
| List | `GET /v1/<resources>` | 200 with a page |
| Deactivate | `DELETE /v1/<resources>/{id}` | 204, soft delete |

`PUT` and `PATCH` are not used in v1. Ledger data is immutable. If editable fields appear later (account metadata, for example), they get `PATCH` with a JSON merge patch.

## Fields

- `snake_case` names. A field means the same thing in every object.
- IDs: UUID v7 strings (time-ordered, so id order is creation order). Entry ids are integers.
- Time: `created_at`, `updated_at`, `expires_at`. RFC 3339 in UTC with microseconds: `2026-12-21T10:15:30.123456Z`.
- Money: an integer `amount` in minor units next to a `currency` (ISO 4217, upper case). Never a float, never a formatted string.
- Booleans read as statements: `allow_negative`, `active`.
- Enums are lower-case strings: `pending`, `hold_capture`. New values may be added in v1, so clients must tolerate unknown ones.
- `null` means "known to be empty". A field that does not apply is still present, as `null`. Objects keep a stable shape.
- Audit: objects created through the API carry `created_by_key_id`, the API key that created them (`null` for objects created by the CLI or the system).

## Metadata

Every object that the client creates accepts `metadata`: the client's own labels (order id, user id). Ledger stores them and never interprets them.

- Flat object of string to string.
- At most 50 keys. Keys 1–40 characters, values up to 500 characters.
- Violations → 422 `validation_error`.

Put the client's references here, not in `description`.

## Lists

- Response `{"data": [...], "next_cursor": "..." | null}`.
- `?limit=` 1–200, default 50. `?cursor=` is the previous page's `next_cursor`, an opaque string.
- Order is ascending by id unless the endpoint says otherwise.
- Filters are query parameters named after the field: `?status=dead`, `?type=transaction.posted`.

## Requests

- `Content-Type: application/json`. Unknown body fields are rejected (`additionalProperties: false`), so typos fail loudly.
- Every `POST` requires `Idempotency-Key` ([ADR 0004](decisions/0004-idempotency-semantics.md)).
- `X-Request-Id` (optional, 1–128 printable ASCII): the client's correlation id. Otherwise the server generates one.

## Responses

- Every response carries `X-Request-Id`. The same id appears in the server logs and in the `request_id` of events caused by the request.
- Errors are RFC 9457 problem documents with codes from [errors.md](errors.md).
- Another tenant's object is 404, never 403.

## Evolving the API

Within `/v1`, changes are **additive only**:

| Allowed in v1 | Requires v2 |
|---|---|
| new endpoint | removing or renaming an endpoint or field |
| new optional request field | making an optional field required |
| new response field | changing a field's type or meaning |
| new enum value, new error code, new event type | changing an error code's status |

Every change updates `api/openapi.yaml`, `docs/errors.md` and `docs/events.md` in the same pull request; the contract test fails otherwise.
