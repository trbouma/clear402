# 019 — Metered Inference and Usage-Based Settlement

**Implementation pilot · Disabled by default · No change to live prices**

The [metered chat API](../website/api-reference/chat-completions.md#metered-inference)
and [operator settings](../website/deployment.md#metered-deepseek-pilot)
are available for isolated testing. Tests use synthetic credits, a simulated
Numes server and disposable receipt storage. Live usage validation is pending.

[Visitor overview](../website/milestone-019.md) · [005 · Payment with Change](005-payment-with-change.md) · [018 · Funded Software Development](018-funded-software-development.md)

A coding agent may send a dozen lines for review on one turn and a whole
source file on the next. Can the provider charge for the amount of text
processed while the buyer still pays with a prepaid token and keeps the change?

## Preserve the existing offer

For fixed-price requests Clear402 quotes an integer price before inference. The hosted chat
adapter returns answer text and discards the provider's usage counts.
Settlement and recovery use the quoted price. Metering needs a distinct
agreement about how the gateway will compute the charge after generation.

Start with a separate, disabled-by-default offer for
`numes-btc://deepseek/deepseek-v4.1-flash-1017` using Clear Brazil Inference
Credits. Keep `inference-numes-deepseek-1017` at one credit per successful
call. Numes bills the operator in BTC. The operator sets retail credit rates
independently and bears any difference in cost.

| Pricing choice | What the buyer approves | Example |
| --- | --- | --- |
| Fixed per call | A known price for one completion | The three purchases in the Goose trial |
| Fixed per service | A known price for a finished product | A World Brief |
| Metered pilot | Input and output rates plus a maximum charge for this call | A code review with variable context |

Limit the first trial to one Clear bearer token, zero mint fees, non-streaming
text and a complete provider response. Leave Lightning, Cashu sats, QR
checkout, prepaid packs, coding tools and existing client defaults unchanged.

## A reproducible charge

These are illustrative retail rates, independent of the live Numes tariff.
A model token measures text. A Cashu token carries spendable value.

| Component | Model tokens | Credits per million model tokens | Credit cost |
| --- | ---: | ---: | ---: |
| Input | 2,000 | 1,000 | 2 |
| Output | 1,500 | 4,000 | 6 |
| Total | 3,500 | | **8** |

For this hypothetical call the buyer presents 100 credits and authorizes at
most 10. The gateway settles 8 and returns 92 in a replacement token.
The 10-credit ceiling is an instruction to the gateway. It is never an
additional debit. The example assumes an output allowance of at least
1,500 tokens and does not describe the running server's output limit.

Use checked integer arithmetic with positive rates. Sum the two components
before rounding up once to the next whole credit.

```text
weighted = input_tokens * input_rate + output_tokens * output_rate
charge = (weighted + 999999) // 1000000
change = tender - charge
```

A successful call with positive usage costs at least one credit. For example,
500 input and 125 output tokens cost exactly one credit together. Rounding
the components separately would double that bill. Disclose this granularity
when comparing rates for short calls.

## From discovery to settlement

1. **Discover.** Keep the [existing fixed-price catalogue](../website/api-reference/models.md)
   compatible. Require explicit client negotiation for metered offers and
   a distinct route ID. Never encode a ceiling as a fixed price or silently
   upgrade a fixed-price client.
2. **Quote.** Return an unpaid HTTP 402 challenge with the model, route,
   mint, unit, full keyset, rate version, rates, denominator, rounding rule,
   usage categories, output limit, tender limit and expiry. Bind the quote
   to the request including history. Keep the customer's maximum charge
   distinct from the value of the offered token.
3. **Authorize.** Require an explicit maximum in whole credits backed by
   sufficient tender. Check the quote, proof eligibility and replay key.
   Bound the full input including system text and history using a verified
   provider-compatible count or conservative upper bound. Enforce the
   smaller of the route's output limit and the output affordable under the
   cap. Reject before dispatch if no safe bound exists or no output fits.
   Disclose any reduced output limit before payment.
4. **Measure.** Retain the provider's validated prompt and completion counts
   alongside the complete answer. Require nonnegative integers within
   bounds and check totals when supplied. Count cached input once within
   prompt usage. Exclude offers with ambiguous or unsupported billing
   categories. Never estimate a final bill from character counts.
5. **Settle.** Recompute the charge under the saved terms. Require
   `0 < charge <= authorized maximum <= tender`. Save the answer, usage
   and charge durably before committing the mint operation. Handle both
   exact settlement and positive change. A metered tender equal to the
   cap can still produce change. Release the answer with the receipt
   after settlement is confirmed.
6. **Reconcile.** Return usage, rate version, applied rates, maximum,
   tender, charge, change amount and any replacement bearer token. The
   client checks the arithmetic and credit identity, saves the result
   securely and can [refresh change](../website/api-reference/funding.md).
   A receipt lets a buyer check the calculation. It does not independently
   prove the provider counted tokens correctly.

## Failure and recovery requirements

Keep the original request, quote, maximum, tender identity and idempotency
key together. Reserve the tender against concurrent use. Never log bearer
tokens or put them in the model context.

| Event | Required behavior |
| --- | --- |
| Quote expired or price changed before acceptance | Require a new quote and approval. |
| Provider failed, truncated the answer, omitted usage or exceeded the bound | Withhold the answer and do not initiate settlement. The operator bears any upstream cost. Release funds only after verified cancellation. |
| Mint outcome uncertain | Keep the tender reserved. Reconcile the original operation before any retry or release. |
| Reply lost after settlement | Recover the saved answer, receipt and same change with the original key. Never buy another completion or issue change twice. |
| Rates changed during recovery | Use the accepted terms. Reject reuse of the key with a different request or ceiling. |

A gateway receiving 100 credits can see the entire token while a purchase
is pending. A buyer who wants to expose only ten can prepare a ten-credit
token before paying. That same eight-credit call would return two credits,
with ninety still outside the gateway.

## Conditions for a pilot

- Verify that the selected Numes model returns consistent usage and honours
  the output bound. Keep metering disabled until both checks pass.
- Test fractional rounding, exact tender, change, one unit over the cap,
  malformed counts, duplicate submissions and conflicting retries.
- Interrupt before and after mint settlement. Recover once under the
  original rates and reconcile the client balance with the receipt.
- Run fixed-price discovery, payment, cancellation and recovery regressions.
  Compare a consented trial receipt with upstream usage before wider rollout.
