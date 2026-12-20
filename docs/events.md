# Events

Every change writes one row to `outbox` in the same database transaction as the change itself. An event therefore exists exactly when its change was committed. Events are read through `GET /v1/events` and delivered to webhook endpoints (stage 3).

## Envelope

The same JSON is the `GET /v1/events` item and the webhook request body:

```json
{
  "id": "01940f5e-7c1a-7b3e-9d2f-1a2b3c4d5e6f",
  "type": "transaction.posted",
  "created_at": "2026-12-21T10:15:30.123456Z",
  "request_id": "req-7f3a",
  "data": { "...": "the object after the change" }
}
```

`data` is the same representation the API returns for that object (`Account`, `Transaction` or `Hold` in `api/openapi.yaml`), produced by the same view class. `request_id` is the `X-Request-Id` of the request that caused the change (`null` for changes made by the scheduler), so a client can match a webhook to its own call.

Services never write events directly: they record them on the unit of work, which writes them to `outbox` at commit ([coding guidelines](coding-guidelines.md#5-clean-code-rules)).

## Catalog

| Type | `data` | Emitted when | Stage |
|---|---|---|---|
| `account.created` | Account | `POST /v1/accounts` succeeds | 1 |
| `transaction.posted` | Transaction (`kind` = `transfer` or `hold_capture`) | `POST /v1/transactions` or a hold capture succeeds | 1 |
| `transaction.reversed` | Transaction (`kind` = `reversal`, `reverses_id` set) | `POST /v1/transactions/{id}/reverse` succeeds | 1 |
| `hold.created` | Hold (`pending`) | `POST /v1/holds` succeeds | 2 |
| `hold.captured` | Hold (`captured`, `transaction_id` set) | capture succeeds; the capture transaction itself also emits `transaction.posted` with `kind` = `hold_capture` | 2 |
| `hold.voided` | Hold (`voided`) | `POST /v1/holds/{id}/void` succeeds | 2 |
| `hold.expired` | Hold (`expired`) | the scheduler expires it | 2 |

Balances are not events of their own: a client learns new balances from the entries in `transaction.*` events or by reading the account.

## Example: `transaction.posted` for a marketplace split

```json
{
  "id": "01940f5e-7c1a-7b3e-9d2f-1a2b3c4d5e6f",
  "type": "transaction.posted",
  "created_at": "2026-12-21T10:15:30.123456Z",
  "request_id": "req-7f3a",
  "data": {
    "id": "01940f5e-7b90-7c11-8a00-0f1e2d3c4b5a",
    "kind": "transfer",
    "reverses_id": null,
    "hold_id": null,
    "created_by_key_id": "01940f40-1111-7000-8000-00000000abcd",
    "description": "Order #1042",
    "metadata": { "order_id": "1042" },
    "created_at": "2026-12-21T10:15:30.120001Z",
    "entries": [
      { "id": 501, "account_id": "01940f5a-0000-7000-8000-000000000001", "amount": -1000, "currency": "KZT" },
      { "id": 502, "account_id": "01940f5a-0000-7000-8000-000000000002", "amount": 950, "currency": "KZT" },
      { "id": 503, "account_id": "01940f5a-0000-7000-8000-000000000003", "amount": 50, "currency": "KZT" }
    ]
  }
}
```

## Delivery contract (stage 3)

Request headers:

| Header | Value |
|---|---|
| `Content-Type` | `application/json` |
| `Ledger-Event-Id` | event `id` |
| `Ledger-Event-Type` | event `type` |
| `Ledger-Signature` | `t=<unix seconds>,v1=<hex HMAC-SHA256(secret, "<t>.<raw body>")>` |

Receiver rules:

1. **Verify the signature** over the raw body before parsing. Reject if `t` is more than 5 minutes old.
2. **Deduplicate by `Ledger-Event-Id`.** Delivery is at-least-once: the same event can arrive more than once.
3. **Do not rely on order.** Retries can reorder events; use `created_at` and the object's own state.
4. **Answer 2xx within 10 s.** Anything else, or a timeout, is retried after 10 s, 1 min, 5 min, 30 min, 2 h and 6 h. After 7 failed attempts the delivery becomes `dead`; it can be retried with `POST /v1/webhook-deliveries/{id}/retry`.
