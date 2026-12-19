# 001 · Three ways to pay for one AI request

**19 December 2026 · Live pilot · Clear402 `3092943`**

Clear402 now accepts a Bitcoin Lightning payment or a Clear credit for
the same question. Someone with a Lightning wallet can pay 21 sats without
first obtaining a community credit. A member with an allocated credit can
spend it through OakGate. Software can continue to pay directly over HTTP.

[Visitor guide](../website/payments.md) · [API and recovery](../website/api.md) · [Deployment](../website/deployment.md)

## What changed

The original gateway returned HTTP 402 and accepted an exact-price Cashu
token on retry. Commit [94a3f46](https://github.com/trbouma/clear402/commit/94a3f46)
added OakGate QR checkout and locked the Acorn dependency with Poetry.
Commit [3092943](https://github.com/trbouma/clear402/commit/3092943) added
Lightning. Both QR methods reuse the same order and answer recovery logic.

At this checkpoint the [pilot routes](../deploy/routes.yaml) offered
Compute Credits, Clear Credits, ImagineIF Credits and Satellite Shares.
Each route selected `gemma3:1b` at one unit of the selected credit or
21 sats per question. These are alternative prices for the service.
Clear402 performs no currency conversion.

## From quote to answer

The browser submits the question without payment. HTTP 402 supplies the
Clear challenge. Only choosing a QR method creates its payment request.

| Choice | What crosses the payment boundary | When the question runs |
| --- | --- | --- |
| Lightning | A 21-sat BOLT11 invoice from [the Safebox mint](https://mint.safebox.dev) | After Acorn claims the deposit and the gateway matches the incoming wallet credit to the quote, invoice and amount. |
| OakGate Wallet | A single-use NUT-18 Clear request delivered by QR, with payment returned over a Nostr relay | After Acorn accepts the matching mint, unit, keyset and exact amount and records the incoming transfer. |
| Direct HTTP 402 | An exact-price `cashuB` token in `X-Cashu`, with the same question, route and idempotency key on retries | After the mint reports the proofs unspent. By default the gateway waits for settlement to release the answer. Optional early replies defer settlement. |

Both QR methods use the same dedicated receiving Acorn. The browser keeps
a private checkout secret in tab storage. SQLite retains the order and
encrypted pending question or completed answer. Refreshing the same tab
can recover the result. An interrupted model call with an uncertain outcome
goes to review to avoid running it twice.

## Evidence and limits

- The deployed service reported both QR options enabled. A fresh browser
  received HTTP 402 and displayed the Lightning button after **Send**.
  The operator subsequently confirmed the live flow was working.
- The 65-test suite passed at this revision. An isolated Clear payment
  used disposable Acorns, a local mint and a relay. After a browser reload,
  the answer appeared and the receiver gained exactly one credit.
- A browser decoded the Lightning QR as 21,000 millisatoshis after reload.
  The automated test simulated wallet settlement. The deployment check
  did not independently reconcile a live Lightning payment.

This remains a single-process pilot. Preserve the receiver key, relay
and receipts database across upgrades. The Clear admin totals cover Clear
credits only. Reconcile sat receipts in Acorn. If payment is uncertain,
retain the reference and investigate before paying again.
