# 019 — Metered Inference and Usage-Based Settlement

**Live milestone · 27 December 2026 UTC · Goose spent 8,343 of 10,000 Inference Credits improving Memory Match at 100× coding rates.**

[Visitor overview](../website/milestone-019.md) · [005 · Payment with Change](005-payment-with-change.md) · [018 · Funded Software Development](018-funded-software-development.md)

## The 100× coding experiment

**How much of an agent’s allowance goes toward carrying the conversation forward?**
We gave Goose a fresh 10,000 Clear Brazil Inference Credits to repair and
extend the [existing Memory Match game](018-funded-software-development.md).
The three credits left from the earlier scoring exercise stayed separate.

Goose used DeepSeek V4.1 Flash 1017 through Numes BTC on
`metered-numes-deepseek-1017-coding`. The operator changed only the
[metered coding rates](../website/deployment.md#whole-credit-coding-experiment).
Input rose from 1,000 to **100,000 credits per million tokens** and output
from 4,000 to **400,000**. The maximum tender and change refresh limit
rose to 10,000 credits. Fixed-price calls and metered text kept their rates.

The finer scale makes small usage differences visible in whole credits.
At these rates, 10 more input tokens add one credit to an otherwise
identical call. Output carries four times the weight. Each call rounds
up once after combining both components. Multiplying an earlier rounded
bill by 100 would also multiply its rounding error.

### Reconstructing the allowance

| Stage | Credits charged | Available after stage |
| --- | ---: | ---: |
| Fresh allowance | 0 | 10,000 |
| Repair gameplay in eight settled turns | 4,559 | 5,441 |
| HTTP 502, same-request recovery attempt and verified cancellation | 0 | 5,441 |
| Add the personal-best display, storage reader and animation | 3,577 | 1,864 |
| Next turn stopped locally before payment | 0 | 1,864 |
| Fresh, tool-free request for the remaining scoring logic | 207 | 1,657 |
| **Total** | **8,343** | **1,657** |

The last column shows spendable balances after reconciliation. During
the 502 incident Goose reserved the entire 5,441-credit token until
cancellation was verified. The original failure cause remains unknown.
The later context refusal created no reservation and required no recovery.

### Why a smaller request fit

The configured per-turn ceiling was 3,000 credits. Goose takes the lower
of that ceiling and the available balance. With 1,864 credits left, the
next request had to fit within 1,864. The pilot estimates input using
the compact request size in UTF-8 bytes plus 256. At the experimental
rates, the bound plus four units per allowed output token must fit within
18,640 units. The accumulated history and tool definitions left no room
for output. This check cannot tell us what the rejected call would have cost.

The saved file already contained most of the feature. A fresh request
described the existing functions, the score format and the tiebreaker.
It asked only for the missing JavaScript, with no tools and a **600-credit
ceiling**. Goose received a snippet using 813 input and 313 output tokens.

```text
charge = ceil((813 × 100,000 + 313 × 400,000) / 1,000,000)
       = ceil(206.5) = 207 credits
change = 1,864 − 207 = 1,657 credits
```

We applied the snippet locally, connected the score display on startup,
handled unavailable storage and fixed a stale card selection after a
mismatch. Six simulated games passed. The **personal-best feature cost
3,784 credits** across both stages. The 207-credit call covered only the
last model response. Local integration and testing consumed no further
Clear402 credits. The browser animation was not visually verified.

### What this means for funded agents

The last successful turn before the context refusal used 5,042 input
tokens and 237 output tokens, costing 599 credits. The fresh turn produced
more output for 207 credits. The requests did different work, so this
comparison illustrates the effect of input size without establishing
a savings percentage.

- **Budget for the next turn.** Tool descriptions, file contents and prior
  results can be billed again each time the harness sends them. Estimate
  the next request before adding another large tool result.
- **Keep progress outside the conversation.** Save edits and a short
  handoff with the remaining task, constraints and relevant function
  names. Start fresh only after reconciling any reserved payment.
- **Measure completed work.** Track total settled credits, failed turns,
  local effort and remaining allowance per assignment. The 100× scale
  improves pricing resolution. Establishing a sustainable rate still
  requires upstream costs and a value per credit.

## Goose fixed a scoring bug for four credits

On 27 December 2026 UTC, the [Goose fork](https://github.com/trbouma/goose/commit/782804aacfa5e941cf68a67dc1504ca30526c525)
used the original rates and started with **7 Inference Credits** left from [Memory Match](018-funded-software-development.md).
It selected `metered-numes-deepseek-1017-coding` on Clear402 for
`numes-btc://deepseek/deepseek-v4.1-flash-1017`. Numes billed the gateway
operator in BTC. Goose paid in Clear Brazil Inference Credits.

The exercise used a separate JavaScript scoring function. It added two
points for each miss. DeepSeek requested an edit, Goose ran the local tool,
and DeepSeek received the result in the next turn. The corrected line was
`return Math.max(0, pairs * 10 - misses * 2);`. Running `node test.js`
locally confirmed **3 of 3 tests passed**, up from 1 of 3. The test run
required no further inference.

### Two quotes, two settlements

| UTC | Response | Cap | Input bound | Input tokens | Output tokens | Unrounded credits | Charged | Balance |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 02:14:47 | Edit tool call | 7 | 3,166 | 842 | 53 | 1.054 | 2 | 5 |
| 02:15:20 | Confirmation | 5 | 3,471 | 909 | 43 | 1.081 | 2 | 3 |

At 1,000 credits per million input tokens and 4,000 per million output
tokens, Clear402 rounded up **once per response**. The two receipts
account for 1,751 input and 96 output tokens. The charges total **4 credits**.
Rounding the combined 2.135 credits just once would yield 3, but the
gateway settled each turn independently. The local edit itself carried no
separate fee.

Goose used the first turn’s change to fund the second. Both Clear402
records showed a saved result with no pending answer. The Goose journal
reported **3 credits available** and the second receipt’s usage and charge.

### Tool selection affects affordability

The full developer toolkit exceeded the seven-credit ceiling before Goose
submitted a token. The balance stayed at seven. Restricting the session to
one tool that could edit the scoring line reduced the request enough to fit.
The first quote included the tool schema. The second also included the
tool call and result.

The coding pilot used `CLEAR402_METERED_CODING_OVERHEAD=256` in addition
to the byte length of the compact UTF-8 coding payload excluding
`max_charge`. Twelve synthetic coding probes preceded activation. The
largest observed excess of input tokens over payload bytes was 34. This
sample supports the pilot setting and should be repeated when the model
or tool format changes. The bound determines whether a turn fits the
allowance. Reported usage determines the charge.

## From OakGate to Clear402 and back

The buyer used OakGate to issue a single Cashu token worth **10 Clear Brazil
Inference Credits**. A test client authorized Clear402 to charge at most
**4 credits** for a short answer about prepaid AI allowances. The request
included synthetic conversation history so that the bill would reflect
more than the final question.

The deployed [metered chat API](../website/api-reference/chat-completions.md#metered-inference)
at `compute.safebox.dev` returned an HTTP 402 quote for
`metered-numes-deepseek-1017`. The client saved the terms and payment
details in an encrypted recovery journal before presenting the token.
Clear402 called `numes-btc://deepseek/deepseek-v4.1-flash-1017` and returned
the completed answer, usage receipt and change in one HTTP 200 response.

### How the quote became a charge

The quote allowed up to 1,708 input tokens, including a 256-token safety
allowance. At the agreed rates the four-credit cap left room for at most
573 output tokens, below the route limit of 1,024. The gateway used those
bounds for authorization and the provider's reported usage for settlement.

| Live receipt | Model tokens | Inference Credits per million | Unrounded credits |
| --- | ---: | ---: | ---: |
| Input, including history | 1,204 | 1,000 | 1.204 |
| Output | 78 | 4,000 | 0.312 |
| **Total** | **1,282** | | **1.516** |

Rounding the combined amount up once produced a **2-credit charge**.
The replacement token held **10 − 2 = 8 credits**. Rounding each component
separately would have overcharged the buyer by one credit.

### Evidence of settlement

| Check | Observed result |
| --- | --- |
| OakGate issuance | One matching outgoing token marked sent for 10 credits. |
| Clear402 settlement | One DeepSeek dispatch matched the receipt. The recorded charge and merchant share were both 2 credits. The answer was saved with no pending answer. |
| Change before redemption | The client checked the mint, unit, keyset, amount and fresh proofs. Clear Brazil reported the 8-credit change unspent. |
| Return to OakGate | The buyer pasted the change into OakGate. Its fingerprint matched one completed redemption by the same wallet that issued the original token. No review remained open for that token. |
| Mint after redemption | Clear Brazil reported both original proofs and the returned change proof spent. |

The OakGate match establishes who accepted the change. A spent proof by
itself cannot identify the recipient. The eight credits returned to the
wallet through redemption. The replacement token cannot be spent again.
No bearer tokens, wallet identifiers or private retry keys are included here.

## Fixed and metered offers coexist

Metering is opt-in and disabled by default on new installations. The pilot
enabled it separately on Beelink. All 14 existing offers were unchanged,
including `inference-numes-deepseek-1017` at one credit per successful
call. Numes bills the operator in BTC. The operator sets the retail credit
rates independently.

| Pricing choice | What the buyer approves | Example |
| --- | --- | --- |
| Fixed per call | A known price for one completion | The three Memory Match purchases in 018 |
| Fixed per service | A known price for a finished product | A World Brief |
| Metered pilot | Input and output rates plus a maximum charge for this call | The Goose coding assignment and OakGate round trip |

The pilot accepts one Clear bearer token with zero mint fees for a
non-streaming text completion. Existing Lightning, Cashu sat, QR, prepaid
pack and coding tool flows keep their own pricing.

### Structured coding turns

A separate [metered coding offer](../website/api-reference/chat-completions.md#metered-coding-conversations)
extends 019 to harnesses. Each tool request and each subsequent answer
settles separately. The harness controls execution, tracks the remaining
allowance and obtains a fresh quote for each new conversation state.

A direct Numes BTC check with synthetic data returned a DeepSeek tool call
(320 input and 97 output tokens), then a final answer after a simulated
tool result (379 input and 49 output). Combined upstream cost was about
0.705 sats. Local tests exercised settlement and recovery with simulated
credits. The live Goose assignment above used a real local edit tool.

## Calculating a charge

Use checked integer arithmetic with positive rates. Sum the two components
before rounding up once to the next whole credit.

```text
weighted = input_tokens * input_rate + output_tokens * output_rate
charge = (weighted + 999999) // 1000000
change = tender - charge
```

A successful call with positive usage costs at least one credit. For example,
at the original rates, 500 input and 125 output tokens cost exactly one credit together. Rounding
the components separately would double that bill. Disclose this granularity
when comparing rates for short calls.

## Whole credits and rate discovery

**Keep the unit simple. Let the rate reflect the economics of the service.**

Clear credits remain indivisible. The provider sets input and output rates
in whole credits per million model tokens. Clear402 combines the two usage
counts at those rates and rounds up once per settled response. Decimal
figures in this report explain the calculation. No fractional balance,
change or remainder carries into the next turn.

### Repricing the Goose receipts

The bold row shows the original scoring trial. The other rows apply alternative rates
to the same recorded usage, without calling the model again.

| Input rate per million tokens | Output rate per million tokens | Edit | Confirmation | Total credits |
| ---: | ---: | ---: | ---: | ---: |
| 500 | 2,000 | 1 | 1 | 2 |
| 750 | 3,000 | 1 | 1 | 2 |
| **1,000** | **4,000** | **2** | **2** | **4** |
| 2,000 | 8,000 | 3 | 3 | 6 |
| 100,000 | 400,000 | 106 | 109 | 215 |

At the 100× rates, the original scoring fix would have cost **215 credits**
for the same usage. Multiplying the rounded four-credit bill by 100 would
give 400. The difference shows how much rounding matters on small calls.

The first two rate sheets produce the same two-credit bill. At the trial
rates, both responses just crossed the one-credit threshold. These two
receipts show where rounding matters, but cannot establish a sustainable
price. The comparison holds usage constant. A higher rate can also make
a request unaffordable under its original cap before inference begins.

### How providers can test a rate sheet

1. **Measure representative work.** Group receipts by model and task type.
   Include short answers, long histories and multi-turn tool use. Record
   token counts, upstream cost, authorized caps and completion outcomes
   without retaining prompts or bearer tokens for pricing analysis.
2. **Compare candidate rates.** Recalculate each turn separately, then
   total the charges per assignment. Check how often a turn crosses a
   whole-credit threshold and how often the quote would exceed the
   remaining allowance. Include requests declined before payment so the
   sample reflects work buyers could not start.
3. **Check both sides of the price.** Compare the provider's realizable
   value per credit with wholesale inference costs, failed calls and the
   desired margin. For buyers, measure how many assignments a typical
   allowance completes and how many credits remain.
4. **Publish and observe.** Test a new rate version on new quotes and
   compare actual outcomes with the estimates. Preserve accepted terms
   for settlement and recovery. Repeat as models, costs and workloads change.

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
   alongside the complete answer. Require positive integers within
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

The gateway temporarily handles the entire bearer token. The spending
ceiling limits the agreed bill. A buyer who wants to expose only four
credits can present a four-credit token and keep six outside the gateway.
At the observed charge, that would return two credits in change.

## What the tests covered

The [pilot configuration](../website/deployment.md#metered-deepseek-pilot)
was `CLEAR402_METERED_RATES=1000,4000,256`. Five direct Numes probes checked
usage and output limits. Two deliberately truncated answers stopped at 16
and 1,024 tokens respectively. Clear402 rejected both for settlement.
Numes included reasoning tokens in completion usage, so visible text alone
cannot reproduce the bill.

Eighteen further probes covered short prompts, code, multilingual text
and histories up to 6,000 characters. All reported input counts were below
the UTF-8 content byte count, with at least 96 tokens of headroom before
the additional 256-token allowance. Repeat these checks when the model,
provider template or history limits change.

The OakGate purchase completed without interruption. Offline tests separately
exercised exact payment, change, malformed usage, cancellation races and
recovery under changed rates. The earlier 100-credit example with 8 charged
and 92 returned was a simulated purchase.
