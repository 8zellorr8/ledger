# Error codes

Every error is an RFC 9457 problem document with `Content-Type: application/problem+json`:

```json
{
  "type": "urn:ledger:insufficient_funds",
  "title": "Insufficient funds",
  "status": 409,
  "detail": "Account 01J… has 100 available, 500 required"
}
```

Clients branch on `type`. `title` stays the same for a given code; `detail` is free text for humans.

**Stored** means the response is saved under the `Idempotency-Key`, and a retry with the same key and body returns it again, even if the state that caused it has changed since. A code that is not stored was raised before the operation took effect, so the client may fix the request and retry with the same key. See [ADR 0004](decisions/0004-idempotency-semantics.md).

| `type` (after `urn:ledger:`) | Status | Stored | Stage | When |
|---|---|---|---|---|
| `unauthorized` | 401 | no | 1 | Missing, malformed, unknown or revoked API key |
| `idempotency_key_required` | 400 | no | 1 | POST without `Idempotency-Key`, or the key is empty, longer than 255 or not printable ASCII |
| `validation_error` | 422 | no | 1 | Body or query invalid: schema, float or string amount, unbalanced entries, duplicate account, bad cursor or limit. Carries an `errors` list |
| `idempotency_key_reused` | 422 | no | 1 | Same key, different method, path or body |
| `currency_mismatch` | 422 | no | 1 | Entry currency differs from the account currency |
| `account_not_found` | 404 | no | 1 | Account does not exist or belongs to another tenant |
| `transaction_not_found` | 404 | no | 1 | Transaction does not exist or belongs to another tenant |
| `insufficient_funds` | 409 | **yes** | 1 | An account with `allow_negative = false` would go below zero available |
| `external_ref_taken` | 409 | **yes** | 1 | Another account of the tenant already has this `external_ref` |
| `already_reversed` | 409 | **yes** | 1 | The transaction already has a reversal |
| `cannot_reverse_reversal` | 409 | **yes** | 1 | The transaction is itself a reversal |
| `hold_not_found` | 404 | no | 2 | Hold does not exist or belongs to another tenant |
| `hold_not_pending` | 409 | **yes** | 2 | Capture or void of a hold that is captured, voided or expired |
| `hold_expired` | 409 | **yes** | 2 | Capture or void after `expires_at`, even before the scheduler marks it |
| `capture_exceeds_hold` | 409 | **yes** | 2 | Capture amount larger than the hold |
| `endpoint_not_found` | 404 | no | 3 | Webhook endpoint does not exist or belongs to another tenant |
| `delivery_not_found` | 404 | no | 3 | Webhook delivery does not exist or belongs to another tenant |
| `delivery_not_dead` | 409 | **yes** | 3 | Manual retry of a delivery that is not `dead` |
| `webhook_url_forbidden` | 422 | no | 3 | URL is not https (outside dev) or resolves to a private, loopback or link-local address |
| `rate_limited` | 429 | no | 4 | More than 600 requests per minute on one key; see `Retry-After` |
| `internal_error` | 500 | no | 1 | Unexpected failure; the transaction was rolled back, a retry is safe |

## Rules for adding a code

1. A new code goes into this table, `api/openapi.yaml` (if it adds a status to an operation) and a test in the same change.
2. A 409 is a business-rule rejection and is stored; everything raised before the operation takes effect is not.
3. Never return 403 for another tenant's object: 404 does not reveal that the object exists.
