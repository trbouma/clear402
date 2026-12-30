---
title: Image generation
description: Discover fixed or metered image pricing, authorize one PNG with a Session API Key and recover the same result after a disconnect.
---

# Image generation

**Opt-in pilot, disabled by default.** One approved purchase buys one
1,024 × 1,024 PNG at low quality from GPT Image 2 through OpenRouter.
It requires a Session API Key funded with Clear Brazil Inference Credits.
The [Taskwell Image Wizard](../milestone-032.md) uses this API.

## Discover the price

1. Read `GET /info` at the gateway root. Look for `services.images`.
   Its absence means there is no offer for new purchases.
2. Send `GET /v1/images/models` with `Authorization: Bearer <session-api-key>`.
   An empty `data` list means this key has no compatible image offer.
3. Show the returned model, provider, settings, credit identity, fixed `price` or
   metered rate and `max_charge`, and download window before asking for approval. Check
   `GET /v1/session/balance` for available and reserved value. The available
   balance must cover the fixed price or maximum charge and fit the advertised `max_tender`.
   Clear402 checks again before purchase.

Chat clients can continue to use `/v1/models`. Image generation uses a
separate catalogue. The public price in `/info` does not authorize spending.

## How much does one image cost?

Fixed offers charge the advertised `price`. A metered offer has
`pricing: metered-v2` and replaces `price` with `max_charge`. Both input
rates are zero. At `output_per_million: 25000000` and `denominator: 1000000`,
one Inference Credit balance can buy output at 25 credits per token.
For example, 99 prompt tokens and 196 completion tokens cost **4,900 credits**.
If the ceiling is 5,000 credits, 201 completion tokens cost **5,000 credits**.
The operator absorbs usage above the approved ceiling.

Verify the returned `receipt.terms` against the approved offer. For metered
purchases, check `receipt.usage` for integer `prompt_tokens`, `completion_tokens`
and their sum in `total_tokens`. Multiply completion tokens by the output rate,
divide by the denominator, round up once to whole credits and apply the ceiling.
This must match `receipt.charged`. Clear402 saves the original usage and
terms for retries even when the provider changes rates or resumes fixed pricing.

## Buy one image

Save the exact request and a unique random idempotency key before submission.
Use the selected offer’s `model` and `rate_version`. The example below uses
placeholders. Send only these three JSON fields and a single printable
prompt of up to 1,500 characters. The server fixes the generation settings.

```http
POST /v1/images/generations HTTP/1.1
Authorization: Bearer <session-api-key>
Idempotency-Key: <unique-random-request-id>
Content-Type: application/json

{
  "model": "openrouter://openai/gpt-image-2",
  "rate_version": "<64-hex-character-version-from-the-image-catalogue>",
  "prompt": "A square poster of a picnic table under maple trees in summer."
}
```

The request sends the prompt to OpenRouter. Keep payment credentials out
of the prompt. The client never needs the upstream API key. Do not send
a Recovery Key, Cashu token, image URL or provider overrides.

On success, decode `data[0].b64_json` as PNG bytes. Check the SHA-256 digest
against `receipt.sha256`. The receipt includes the operation ID, approved
terms, credits charged, remaining balance at settlement and `expires_at`
in Unix seconds. The current session balance may change after settlement.
Clear402 keeps the change in the session.

## Recover a result

Repeat the identical POST with the same Session API Key and idempotency key
after a disconnect. Keep that key unique across chat and images. A replay
of a settled purchase returns the same file and receipt within **24 hours**.
Download before closing the session. Closing disables the spending key.

| Result | Client action |
| --- | --- |
| 402 insufficient credits | Top up with the same credit identity before attempting a new purchase. |
| 409 stale image price | Refresh the catalogue and obtain fresh approval. |
| 409 request already bound | Restore the original request. A different prompt needs a new purchase. |
| 409 busy or 429 image busy | Wait and retry the identical request. |
| 503 purchase pending | Keep the reservation. Retry the original request. The owner can also reconcile with the Recovery Key at `POST /v1/session/recover`. |
| 502 image generation failed, 504 image timeout or 409 purchase not charged | The buyer was not charged. A new generation requires a fresh request ID and approval. |
| 410 image expired | Retain the receipt. The file is no longer downloadable. |

A reservation can temporarily cover the entire session balance. Only the
fixed or metered charge settles. On an ambiguous wallet result, recovery
uses the saved image and original payment operation. It never generates
a replacement image.

## Operator configuration

Enable sessions and session inference with encrypted storage, Inference
Credit change support and a server-side `CLEAR402_OPENROUTER_API_KEY`.
Set `CLEAR402_SESSION_IMAGE_PRICE` to a positive integer up to the smaller
of 10,000 and the session tender limit. Leave both settings blank to disable sales.

For fixed pricing, leave `CLEAR402_SESSION_IMAGE_OUTPUT_PER_MILLION` blank.
For the metered pilot, set both values and restart the service.

```dotenv
CLEAR402_SESSION_IMAGE_PRICE=5000
CLEAR402_SESSION_IMAGE_OUTPUT_PER_MILLION=25000000
```

The price setting becomes the maximum charge. Rates are positive whole
credits per million output tokens, up to 999,999,999. If OpenRouter omits
usable token counts, Clear402 returns `502 image_invalid_usage` after
verifying no charge. It never substitutes the ceiling for missing usage.

Keep session inference, the original receiver, payment journals and change
support available for recovery after pausing.

Check [OpenRouter's image API](https://openrouter.ai/docs/guides/overview/multimodal/image-generation)
and upstream costs before choosing a price. A provider may bill the
operator for a generation whose response never arrives. Test privately
before exposing both routes. Allow time for the 150-second upstream timeout
plus settlement. Bound response buffering for a base64 image of up to
6 MiB decoded. Two image requests per process may run concurrently.

Clear402 encrypts image bytes in the receipts database and retains
settlement metadata separately. A cleanup task runs at startup and every
ten minutes. Unresolved payments retain their staged file for recovery.
Plan disk space and backup retention accordingly.
