# Funding gateway

**Opt-in pilot · Clear Brazil Inference Credits**

A harness can collect a top-up before buying inference. The gateway returns a
bearer token for the application to store. Funding never runs a model or
changes an assignment budget. Existing tokens can still
[pay directly](chat-completions.md).

Check the gateway's `GET /info` response first. Its optional `funding`
object advertises the exact mint, unit, keyset ID, receiver, relay, paths,
zero fee and maximum amount. If absent, funding is disabled. Offering a
model for that credit does not enable funding. The pilot uses a private
connection to Clear Brazil and requires operator setup.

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
The amount must be a whole number from 1 to 1,000. The gateway chooses
the mint. Client-supplied network destinations are rejected.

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

[See the Taskwell example](../milestone-016.md)
