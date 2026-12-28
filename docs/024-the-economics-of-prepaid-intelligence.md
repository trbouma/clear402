# 024 — The Economics of Prepaid Intelligence

**27–28 December 2026 · 52 settled Qwen3 Coder calls · 387,450 Inference Credits charged · $0.0860436 in OpenRouter fees**

[Visitor overview](../website/milestone-024.md) · [Session totals and pricing scenarios (CSV)](../website/assets/024-qwen-settlements.csv) · [021 · Provider pricing](021-clear402-as-a-reference-implementation-for-inference-providers.md) · [023 · Funded agent lifecycle](023-the-complete-lifecycle-of-a-funded-agent.md)

## What does the provider have to cover?

Goose spent 100,000 Clear Brazil Inference Credits in ten calls while
repairing a game. OpenRouter billed the Clear402 operator **$0.0163298**
for those calls. The credits measured what Goose surrendered under the
offer. The dollars measured the cost of supplying inference. To calculate
a margin, the operator would also need the value it can realize from
the treasury for those credits and its other operating costs.

We compared the OpenRouter activity export with Clear402 receipts to
measure that gap across several workloads. All dollar amounts are USD.

## Reconciling the export

The export covered 69 calls across two UTC dates. All 60 Qwen3 Coder
calls used DeepInfra through OpenRouter. We matched the Qwen route,
exact prompt and completion counts, and receipt time against the export’s
creation time plus generation duration. We allowed a ten-second window.
Each of the 52 completed receipts matched a distinct generation within
one second. Session labels below come from the test history.

| Activity | Calls | OpenRouter cost | Treatment |
| --- | ---: | ---: | --- |
| Qwen with a completed Clear402 receipt | 52 | $0.0860436 | Included in pricing comparisons |
| Qwen responses ending at the output limit | 4 | $0.0066826 | Billed upstream, no matching settlement |
| Direct Goose calls to Qwen | 4 | $0.0069002 | Outside Clear402 |
| Mistral Small | 9 | $0.000253975 | Outside this Qwen analysis |
| **Entire export** | **69** | **$0.099880375** | |

The four cutoffs illustrate a cost that a settlement-only report misses.
Including them brings the Qwen gateway trial to **$0.0927262**. Direct
Goose and Mistral traffic are excluded from that subtotal. A missing
settlement alone cannot establish whether a bearer token is safe to reuse.

## What settled

| Session group | Calls | Output tokens | Credits charged | OpenRouter cost |
| --- | ---: | ---: | ---: | ---: |
| Earlier Goose coding turn | 1 | 51 | 1,730 | $0.0005547 |
| Goose · Bitcoin Savings Dashboard | 3 | 4,183 | 16,361 | $0.0060700 |
| Goose · World Clock | 1 | 3,708 | 5,547 | $0.0042597 |
| Goose · Inference Cost Calculator | 6 | 4,351 | 37,388 | $0.0096445 |
| Taskwell · Bitcoin Savings Calculator | 1 | 2,570 | 2,637 | $0.0025901 |
| Taskwell · Arcade game | 1 | 2,512 | 2,587 | $0.0025345 |
| Goose · Arcade build and revision | 13 | 8,373 | 100,000 | $0.0184576 |
| Goose · Arcade resumed repairs | 10 | 1,236 | 100,000 | $0.0163298 |
| Goose · Arcade fresh session | 13 | 4,312 | 100,000 | $0.0158579 |
| Goose · The Curious Corner | 2 | 4,671 | 11,200 | $0.0058666 |
| Taskwell · The Curious Corner | 1 | 3,856 | 10,000 | $0.0038782 |
| **Matched receipts** | **52** | **39,823** | **387,450** | **$0.0860436** |

The first 49 calls used one credit per input or output token. The final
three used four credits per output token and free input. The historical
column records actual settlement, including per-call and remaining-balance
limits. Sixteen calls charged exactly 10,000 credits. Two final arcade
calls exhausted smaller remaining balances of 6,415 and 8,872 credits.
The later change
to one credit per output token came after the export.

## What the cache was worth

The matched calls used 378,602 input tokens. OpenRouter reported 336,800
of them as cached, **89.0%** of input. Subtracting that subset leaves
41,802 uncached tokens. The following effective rates reproduce each of
the 60 Qwen rows in this sample. They describe this export only.

| Usage category | Tokens in matched calls | USD per million | Cost |
| --- | ---: | ---: | ---: |
| Uncached input | 41,802 | $0.30 | $0.0125406 |
| Cached input | 336,800 | $0.10 | $0.0336800 |
| Output | 39,823 | $1.00 | $0.0398230 |
| **Total** | **418,425** | | **$0.0860436** |

At the uncached rate, the same input would have cost an additional
**$0.0673600**. The export’s total cost already includes the discount.
Even after that discount, reading the prompt cost more than writing the
answer across the matched calls.

## Repricing the same calls

We held the 52 successful generations fixed. For each call we multiplied
the three token counts by their respective rates, added the results,
divided by one million and rounded up once to a whole credit. We retained
a 10,000-credit per-call ceiling. Neither simulated schedule reached it.
These are arithmetic comparisons, not additional purchases or predictions
of how long an agent would continue with a different balance.

| Schedule | Uncached input | Cached input | Output | Credits across 52 calls |
| --- | ---: | ---: | ---: | ---: |
| Historical settlements | Varied | Varied | Varied | 387,450 |
| Output only | 0 | 0 | 1,000,000 | 39,823 |
| Illustrative rates proportional to upstream cost | 300,000 | 100,000 | 1,000,000 | 86,068 |

Rates are Inference Credits per million tokens. Output-only pricing would
reduce the credits collected by **89.7%** for the same upstream bill.
The proportional example yields 86,043.6 credits before rounding and
86,068 after rounding each call. It uses a convenient scale for comparing
rates. It establishes no redemption promise or dollar peg.

## Where output-only pricing is exposed

Divide the upstream bill by the simulated output credits and multiply by
one million. This gives the dollar value the provider would need to realize
per million credits to cover just the model fees for that workload.

| Workload | Output-only credits | Model fees per million credits |
| --- | ---: | ---: |
| Taskwell · The Curious Corner | 3,856 | $1.01 |
| Goose · The Curious Corner | 4,671 | $1.26 |
| Goose · Arcade resumed repairs | 1,236 | $13.21 |
| All matched calls | 39,823 | $2.16 |
| Matched calls plus four upstream cutoffs | 39,823 | $2.33 |

During the resumed repairs, Goose supplied 124,958 input tokens to obtain
1,236 output tokens. The provider paid for 12,990 new and 111,968 cached
input tokens. A customer paying only for output would contribute just
1,236 credits toward all that work. The same model serving a short prompt
and writing a long page has very different economics.

## What to measure next

Compare candidate [rate sheets](../website/deployment.md#metered-rate-sheet)
against real receipts before changing an offer. Track cache hits, failures,
unbilled usage above ceilings and cost per completed assignment by workload.
Include hosting, payment processing, support and treasury redemption terms
before estimating margin. Measure whether the result actually works, too.
The arcade trials show that paying for more turns does not ensure a repair.

The [aggregate CSV](../website/assets/024-qwen-settlements.csv) includes
the three usage counts, actual charges and both simulated totals per group.
The raw export, account identifiers, prompts and payment credentials stay private.
