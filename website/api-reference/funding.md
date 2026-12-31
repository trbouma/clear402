# Funding gateway

**Opt-in pilot · Multiple Clear mints and credit types**

A harness can collect a top-up before buying inference. The gateway returns a
[Credit Key](../concepts.md) for the application to store. This flow gives
the client transferable value. To add funds to an Inference Session,
use the [session top-up flow](overview.md#use-a-prepaid-key). Funding never runs a model or
changes an assignment budget. Existing tokens can still
[pay directly](chat-completions.md).

The optional existing balance on a claim, refresh input and split input
accept either standard Cashu V4 or OakGate’s Bech32m sharing format.
Responses default to `cashuB`. Send `X-Clear-Token-Format: bech32m` for a
`cashub1` result, including both legs of a split. The gateway restores the
original V4 spelling before contacting the mint. Claim credentials, payment
request QR codes and proof status identifiers keep their existing formats.
See [token formats](overview.md#token-formats).

Check `GET /info` before funding. Match an entry in `funding_credits` by
**mint, unit and full keyset_id**. Use only the operations advertised on
that entry. A credit may support refresh without QR top-ups. Check the
fee and amount limit and verify the receiver and relay for QR payments.
A model listing alone does not establish funding support.

The original `funding` object still describes Clear Brazil Inference
Credits when configured. Older servers may return only that object.
If neither field exists, funding is disabled. The examples below use
Inference Credits. Never substitute another balance when a match is missing.

## Before requesting a payment

Create three independent random values and save them securely with your
local deposit record **before** sending a request. The examples use Python.

```python
import hashlib
import secrets

creation_key = secrets.token_hex(32)
claim_key = secrets.token_hex(32)
credential = secrets.token_hex(32)
claim_hash = hashlib.sha256(bytes.fromhex(credential)).hexdigest()
```

The credential authorizes collection of this quote only. Keep it out of
the QR, logs, prompts and URLs. Use HTTPS and disable redirects. The
gateway sees any tokens and credentials you send it.

## 1. Request a top-up

`POST /v1/funding/quote`

Send JSON with these four fields. Substitute the actual claim hash.
Use a whole amount from 1 through the matching offer’s `max_quote_amount`,
falling back to `max_amount` when the field is absent. Clear Brazil
Inference Credits support up to **100,000** per QR request. Other credits
retain the **1,000** limit. The gateway chooses the mint and rejects
client-supplied destinations.

Check the receiving application's balance and storage limits before
displaying the QR. If the deposit plus an existing token exceeds 1,000,
claim the deposit on its own and store it separately.

```http
Content-Type: application/json
Idempotency-Key: <creation_key>

{
  "amount": 100,
  "unit": "cmu-008057f10479383f",
  "keyset_id": "01cce3f368fe30d2557424c024ad6f6d5320f7934129c7d6b914fd9e2e5e3354e7",
  "claim_hash": "<claim_hash>"
}
```

Save the returned `quote` ID. Verify `amount`, `mint`, `unit`, `keyset_id`
and `expires` (Unix seconds). While `status` is `UNPAID` and the quote
has time left, display only the returned `request` string as a QR code.
OakGate scans it and sends the existing credits to Clear Brazil. The
mint gives the payer five minutes. Stop displaying the QR on expiry or
detection. Repeat a lost creation request with the original key and body.

## 2. Check status

`GET /v1/funding/quote/{quote}`

```http
Authorization: Bearer <credential>
```

Poll every few seconds. `DETECTED` means the transfer is in progress.
`PAID` means the mint settled the transfer. Proceed to claim.
`CLAIMED` means a result is recorded. Retry the original claim if needed.
`EXPIRED` means the deadline passed before settlement. Reconcile any
payment already sent before starting another. Status never includes a token.

## 3. Collect a token

`POST /v1/funding/claim`

```http
Content-Type: application/json
Authorization: Bearer <credential>
Idempotency-Key: <claim_key>

{"quote": "<quote>"}
```

To combine an existing balance with the deposit, reserve that balance
locally first. Include one compatible token **on the first claim** instead
of sending the plain body above.

```json
{"quote": "<quote>", "token": "cashuB…"}
```

The combined amount must be at most 1,000. The optional token is limited
to 8,192 characters and the mint accepts at most 128 proofs across both
inputs. Plain deposits can arrive with many small notes. A token
longer than 8,192 characters can be collected but cannot be submitted
directly in the inference header. Keep it safe for a compatible wallet.
Only use ordinary unconditional notes. The example below shows
a 75-credit balance combined with a 100-credit deposit. Values are shortened.

```json
{
  "quote": "<quote>",
  "status": "CLAIMED",
  "mint": "https://brazil-mint.safebox.dev",
  "unit": "cmu-008057f10479383f",
  "keyset_id": "01cce3…54e7",
  "funded_amount": 100,
  "amount": 175,
  "token": "cashuB…"
}
```

Check the returned amounts and credit identity. Commit the replacement
token, retirement of the reserved input and deposit ID together. Record
only `funded_amount` as incoming. Replaying the claim returns the original
result, even if the token has since been spent.

## Recovery

| Response | Action |
| --- | --- |
| 400 or 404 | Check request fields, quote ID and private credential. Never expose them in diagnostics. |
| 409 `not_paid` | Check status again. No claim has started. |
| 409 `consolidation_unavailable` or `existing_unavailable` | The gateway declined before binding the claim. Reconcile the old token separately. A plain claim is possible. |
| 409 `retry_original` or `claim_in_progress` | Resume the original claim with its original key and body. |
| Timeout, 429, 502 or 503 | Keep the input reserved. Back off and repeat the identical request. |
| 409 `review_required` | Stop automatic retries. Preserve the deposit and contact the operator for reconciliation. |

After an uncertain combined claim, never switch to a plain claim or
spend the old token. Resume promptly. The mint's consolidation recovery
window is 24 hours. The gateway stops automatic recovery 100 seconds
early when the final result remains unknown. Completed claims remain
replayable from the gateway journal.

## Optional token operations

With `CLEAR402_FUNDING_TOKENS=1` and private funding connections configured,
`GET /info` adds `refresh`, `split`, `checkstate`, `max_ys` and
`recovery_seconds` to each funding offer. These paths describe server configuration.
Your reverse proxy must also permit access. The original quote and claim
workflow works independently of this option.

Send JSON with `Content-Type: application/json`. Omit query parameters,
`Authorization` and `X-Cashu`. The gateway selects the configured mint from the
token and checks every proof against the approved credit. Each exchange
accepts one ordinary `cashuB` or `cashub1` token of up to 8,192 characters, 128 proofs and
a default maximum of 1,000 credits. For refresh only, use the matching
offer’s `max_refresh_amount` when present, otherwise use `max_amount`.
The optional Inference Credit refresh limit can reach 100,000 independently
of the QR limit. Consolidation and splitting remain capped at 1,000.
The fee is zero.
The gateway and mint can see the tokens. Use an independently operated
wallet for private, client-blinded exchanges.

### Refresh or split a token

Save the exact input, operation, start time and a new private
`Idempotency-Key` (32 random bytes encoded as 64 lowercase hex characters)
before submitting either POST. Reserve the input until settlement.

| POST path | JSON body | Result |
| --- | --- | --- |
| `/v1/funding/refresh` | `{"token":"cashuB…"}` | A fresh `token` of equal value |
| `/v1/funding/split` | `{"token":"cashuB…","amount":1}` | Separate `payment` and `change` tokens |

The split amount must be a positive integer below the input value.
For an eight-credit input, the split response has this shape.

```json
{
  "mint": "https://brazil-mint.safebox.dev",
  "unit": "cmu-008057f10479383f",
  "keyset_id": "01cce3f368fe30d2557424c024ad6f6d5320f7934129c7d6b914fd9e2e5e3354e7",
  "amount": 8,
  "payment": {"amount": 1, "token": "cashuB…"},
  "change": {"amount": 7, "token": "cashuB…"}
}
```

The top-level amount is always the original total. Verify the credit
identity and amounts. Save all replacements and retire the input atomically
before delivering either token. Never credit a replay twice.

Clear retains the encrypted result for 24 hours. Clear402 passes the
original retry key to Clear and keeps no separate exchange receipt. On
timeout, 429 or 5xx, back off and replay the identical request with the same
key promptly, even if the input now shows spent. Clear's drain mode allows
existing receipts to be recovered. On a conflict, inconsistent result or
expired recovery window, preserve the reservation for review. A 409
`operation_unavailable` means Clear402 could not verify the required mint
capability on this attempt. It cannot rule out a previous successful swap.

### Check proof status

Proof IDs carry no credit identity. Send `POST /v1/funding/checkstate`
with `{"unit":"<CMU>","keyset_id":"<full ID>","Ys":["<proof ID>"]}`.
The original `{"Ys":["<proof ID>"]}` form selects only the Inference
Credit route and fails if that route is absent.
Send 1–128 distinct compressed public proof IDs (66 lowercase hex
characters each), without a token, secret or retry key. The response
`{"states":[{"Y":"<proof ID>","state":"UNSPENT"}]}` follows input order.
Possible values are `UNSPENT`, `PENDING` and `SPENT`. A status check
neither verifies a token's signature nor reserves funds. An incomplete or
invalid status response leaves the outcome unknown.

[See the Taskwell example](../milestone-016.md)
