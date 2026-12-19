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
| GET /admin | Public, read-only overview of accepted CMUs, model routes, prices, confirmed receipts and spendable balances |
| GET /health | Local gateway status and version |
| GET /info | Public capabilities and configured routes |
| GET /api/terms | Price, model, identity and challenge |
| POST /api/chat | One question of up to 500 characters |
| GET /api/free | Free connectivity check |
| GET /api/paid | Paid test returning fixed content |

Use the same `unit` and URL-encoded `mint` query parameters on terms and
paid requests. Omitting both selects the default route. Each question is
independent. Ollama receives the current question and a system instruction.

## Payment timing

Clear402 verifies the route and exact amount, derives each Cashu proof’s
Y locally and sends only those identifiers to the configured mint’s
`/v1/checkstate`. Every proof must be reported UNSPENT. The gateway asks
the model for a complete answer. By default it checks the proofs again
and waits for a matching Acorn receipt before releasing the answer.

When `/api/terms` reports `early_reply: true`, chat saves the answer and
queues the token in a single database transaction. HTTP 200 returns
`detail`, `ticket` and `settlement`. Only `settled` confirms payment.
Poll `GET /api/settlement` with the ticket in the `X-Clear402-Ticket`
header. Keep the ticket private. A `pending` result means the gateway is
still processing the payment. For `review`, keep the retry ID and contact
the operator. Do not submit another payment. The paid GET still waits for
settlement.

The spent list cannot authenticate or reserve a proof. Invalid or competing
payments may consume model time without producing a sale. Apply rate limits
at the proxy. Protect pending answers like completed answers because both
may contain prompt content.

## Decide whether to retry

| HTTP | Action |
| --- | --- |
| 200 | Read the answer in `detail`. Identical retries return the stored result. |
| 400 | Check the request and route before submitting a token. |
| 402 | Review the quoted price before paying. |
| 409 | Check the existing purchase or wallet receipt before spending again. |
| 502 | If the gateway reports a model failure before payment, keep the token and retry. Treat an unexpected proxy error as uncertain. |
| 503 or timeout | Retry with the identical route, message, token and ID. Reconcile unresolved receipts in Acorn. |

A saved answer lets the same request resume settlement after a restart.
When Acorn already has a receipt ID, the gateway resumes that receipt
directly because its own successful swap may have spent the original proofs.
A crash before saving the answer can require generating it again. Older
unresolved paid requests require operator reconciliation. No automatic
refund is available.
