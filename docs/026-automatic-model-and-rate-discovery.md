# 026 — Automatic Model and Rate Discovery

**One allowance paid for two coding models, each with its own pricing rules.**

[Visitor overview](../website/milestone-026.md) · [Credit Keys](025-credit-keys-and-prepaid-intelligence.md) · [Metered settlement](019-metered-inference-and-usage-based-settlement.md) · [Goose implementation](https://github.com/trbouma/goose/commit/d3b43fea11dc8740009a9835b5fcb27395d4d914)

[![Goose starts with 972 credits. Mistral Small charges 1 credit per call. Goose uses the 971-credit change to pay Qwen3 Coder for 210 output tokens and receives a new Credit Key worth 761 credits.](../website/assets/goose-discovery.svg)](../website/assets/goose-discovery.svg)

## The experiment

On 28 December 2026 we asked the Clear402-enabled Goose CLI to write a
JavaScript compound-interest function with monthly contributions and a
short example. We chose Mistral Small and then Qwen3 Coder, both served
through OpenRouter. Goose started with **972 Clear Brazil Inference Credits**
remaining from an earlier test. It needed no new deposit or OpenRouter API
Key to switch models.

| Coding offer | Opening credits | Rate during the test | Charged | Change |
| --- | ---: | --- | ---: | ---: |
| Mistral Small 3.2 24B | 972 | 1 credit per call | 1 | 971 |
| Qwen3 Coder | 971 | 1 credit per output token | 210 | 761 |

Both offers accepted the same mint, unit and keyset. The original Cashu
proofs were spent on the first purchase. Goose saved the change as a
replacement Credit Key and used that key for the second purchase.
The two settlements reconcile to **211 credits spent and 761 remaining**.

## What Goose discovers

The user selects the model. The [Goose fork](https://github.com/trbouma/goose/blob/d3b43fea11dc8740009a9835b5fcb27395d4d914/CLEAR402.md)
can list compatible offers without opening the payment journal or buying inference.

```sh
goose clear402 models
```

1. **Find coding offers.** Goose reads the fixed catalogue at
   `GET /v1/models` and the metered catalogue at
   `GET /v1/models?operation=metered-coding`. It checks the credit
   identity, model, provider and route and requires non-streaming tool
   support. A separate metered Mistral text offer did not qualify for
   the coding session.
2. **Fit the request.** Goose checks the advertised message and tool
   limits and respects a smaller requested output limit. In the unpaid
   check it reduced a 16,384-token request to Mistral’s 4,096-token
   maximum. Qwen advertised 16,384, subject to the buyer’s spending limit.
3. **Verify the price before paying.** For the fixed offer, Goose compares
   the catalogue with `GET /api/terms?route=inference-mistral` and checks
   the HTTP 402 challenge. For `metered-openrouter-qwen3-coder`, it checks
   the rate version and verifies that the quote matches the request,
   advertised rates, expiry and charge ceiling.
4. **Save and settle.** Goose records the purchase locally before sending
   payment. It checks the response and charge, verifies change and refreshes
   it through the funding gateway. Recovery uses the saved request and
   payment identity even if the catalogue changes.

## Why Qwen charged 210 credits

The Standard mode ceiling was **500 credits**. Goose presented a
971-credit key. Clear402 reported 775 input tokens and 210 output tokens.
The advertised rates per million tokens were zero for both cached and
uncached input and 1,000,000 credits for output. At those rates the full
500-credit budget could cover 500 output tokens.

```text
Input charge      775 tokens at zero                         =   0 credits
Output charge     210 × 1,000,000 / 1,000,000                 = 210 credits
Change            971 − 210                                  = 761 credits
```

The provider was temporarily unavailable. An earlier attempt was
cancelled after verification of zero charge. A subsequent attempt also
encountered an outage. Running `goose clear402 recover` on that pending
request retrieved the answer. Clear402 recorded one metered settlement
for the test, and Goose reported 761 available. The reservation had
temporarily made the entire 971-credit key unavailable.

## What this establishes

The harness can apply two commercial offers through one payment flow.
The provider publishes rates and capabilities, the user chooses a model
and spending limit, and Goose checks the terms. The prices above describe
this run. They do not measure OpenRouter’s cost or establish a general
price comparison between the models.

[API models and offers](../website/api-reference/models.md) · [Provider pricing](021-clear402-as-a-reference-implementation-for-inference-providers.md) · [Payment recovery](023-the-complete-lifecycle-of-a-funded-agent.md)
