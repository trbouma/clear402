# HTTP API and retries

## Request a quote

```sh
curl -i http://127.0.0.1:3341/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"How does the payment work?"}'
```

The unpaid response is HTTP 402. Decode the `X-Cashu` header as a `creqA`
payment request. Compare the mint, unit and amount to trusted local settings.
Check the full keyset and model in `GET /api/terms` before paying.

Send the same JSON and route with a single `X-Cashu` header containing
the exact cashuB token and an `Idempotency-Key` of 16–128 letters, digits,
underscores or dashes. Generate a fresh random ID per purchase. Keep both
values private and available until the result is known. Use a client that
disables redirects. The retry header extends the [NUT-24 flow](https://github.com/cashubtc/nuts/blob/main/24.md).

| Endpoint | Purpose |
| --- | --- |
| GET /health | Local gateway status and version |
| GET /info | Public capabilities and configured routes |
| GET /api/terms | Price, model, identity and challenge |
| POST /api/chat | One question of up to 500 characters |
| GET /api/free | Free connectivity check |
| GET /api/paid | Paid test returning fixed content |

Use the same `unit` and URL-encoded `mint` query parameters on terms and
paid requests. Omitting both selects the default route. Each question is
independent. Ollama receives the current question and a system instruction.

## Decide whether to retry

| HTTP | Action |
| --- | --- |
| 200 | Read the answer in `detail`. Identical retries return the stored result. |
| 400 | Check the request and route before submitting a token. |
| 402 | Review the quoted price before paying. |
| 409 | Check the existing purchase or wallet receipt before spending again. |
| 502 | Payment succeeded but the model outcome is unresolved. Keep the retry ID and contact the operator. |
| 503 or timeout | Retry with the identical route, message, token and ID. Reconcile unresolved receipts in Acorn. |

The gateway records model dispatch before requesting inference. If the
process stops at that point, the operator must reconcile the purchase.
There is no automatic refund or second model call.
