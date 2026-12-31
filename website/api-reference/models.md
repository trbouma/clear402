# Models and offers

<span class="api-method">GET</span> `/v1/models`

Discover the models available through this gateway and the payment options for each one. The public catalogue below requires no credentials or payment.

For an [Inference Session](overview.md#use-a-prepaid-key), send
`Authorization: Bearer <prepaid-key>` to the same path without query
parameters. The result is filtered by the session’s credit identity and
available offers. An empty list can coexist with a funded balance.
The query selectors below apply to public discovery.

```bash
curl -sS https://compute.safebox.dev/v1/models
```

## Metered offers

Query `GET /v1/models?operation=metered` for text or
`GET /v1/models?operation=metered-coding` for tool conversations.
Each result is an offer. The same model may have multiple credit types
and rates. Match the route, model, mint, unit and keyset. Check
`input_per_million`, `output_per_million`, `rate_version`, `max_tender`
and `output_limit` before [requesting a quote](chat-completions.md#metered-inference).
For `metered-v2`, also check `cached_input_per_million`. The input
rate applies only to uncached tokens. Skip unfamiliar pricing versions
before tendering credits.
An empty list means that operation has no active metered offers.
[Configure the rate sheet](../deployment.md#metered-rate-sheet).

## Coding support

Look for `data[].clear402[].coding.version` equal to `1` and `coding.tools` equal to `true` on the **selected offer** before sending a [coding conversation](chat-completions.md#coding-conversations). Another offer for the same model may support only ordinary chat. The optional object also gives the gateway limits. It does not guarantee the upstream model has room for every input.

For usage-based coding, query `GET /v1/models?operation=metered-coding`
separately. Each [metered coding offer](chat-completions.md#metered-coding-conversations)
includes its own rates and capabilities directly on the offer.

## Response

Each `data[]` entry represents one model. Its `clear402[]` array contains the offers for that model. This excerpt shows one offer with the keyset and quote shortened for display.

```json
{
  "object": "list",
  "data": [{
    "id": "openrouter://mistralai/mistral-small-3.2-24b-instruct",
    "object": "model",
    "created": 0,
    "owned_by": "clear402",
    "clear402": [{
      "route_id": "inference-mistral",
      "model": "openrouter://mistralai/mistral-small-3.2-24b-instruct",
      "mint": "https://brazil-mint.safebox.dev",
      "unit": "cmu-008057f10479383f",
      "keyset": "01cce3f3…",
      "price": 1,
      "change": {"max_tender": 10, "quote": "…"}
    }]
  }]
}
```

| Field | Meaning |
| --- | --- |
| `id` | Exact model ID for the request body. Keep any provider prefix. |
| `route_id` | Optional name for a particular model and payment option. Pass it as `?route=`. |
| `mint`, `unit`, `keyset` | Issuing mint URL, denomination and full keyset ID. Verify all three. |
| `price` | Integer price for one answer in the selected unit. |
| `friendly_name`, `provider` | Display information when available. Never authorize a payment by name alone. |
| `change` | Optional tender limit and opaque quote. For [multi-token payments](chat-completions.md#multiple-tokens-one-change-token), check `max_tokens` and `max_payment_bytes`. Cashu sat offers also include fee limits. |
| `lightning_sats` | Optional invoice price for [Lightning checkout](../api.md#optional-lightning-payments). Direct Cashu payments require a separate `sat` offer. |

## Route terms

<span class="api-method">GET</span> `/api/terms`

Choose a named route or supply URL-encoded `mint` and `unit` together. Use a named route when several offers share an asset. With no selector, this endpoint returns the default offer.

=== "Inference Credits"

    ```bash
    curl -sS 'https://compute.safebox.dev/api/terms?route=inference-mistral'
    ```

=== "Cashu sats"

    ```bash
    curl -sS 'https://compute.safebox.dev/api/terms?route=cash-gemma'
    ```

The response contains the offer fields plus the following settings.

| Field | How to use it |
| --- | --- |
| `challenge` | Encoded Cashu request for the service price. Preview mode can return `null`. |
| `history_turns`, `history_chars` | Maximum complete prior exchanges and combined history characters. |
| `early_reply` | An answer can arrive before final settlement on eligible exact payments. |
| `preview`, `paid_stub` | Identify simulated payments or scripted replies. Check both before buying inference. |
| `qr`, `prepay_max` | Optional browser checkout and prepaid capabilities. |

## Verify an offer

1. Match the gateway, model, mint, unit, full keyset and price to the sponsor’s approved settings.
2. Send the intended [chat request](chat-completions.md) without payment. Decode the `X-Cashu` challenge returned with HTTP 402 using a Cashu client. Compare its amount, unit and mint with the selected offer.
3. Check the budget and any fee cap. For change, save the exact `change.quote` and original purchase details before paying.

Use the full values returned by the gateway. A display label or a shortened keyset cannot identify a balance safely.
