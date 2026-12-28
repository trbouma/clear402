# 023 — The Complete Lifecycle of a Funded Agent

**Live milestone · Goose spent a 100,000-credit allowance across 13 settled calls and stopped at zero.**

[Visitor overview](../website/milestone-023.md) · [018 · Funded software development](018-funded-software-development.md) · [019 · Metered inference](019-metered-inference-and-usage-based-settlement.md) · [020 · Harness economics](020-economic-awareness-in-funded-agent-harnesses.md) · [022 · Funded subagents](022-funded-subagents-and-the-distribution-of-purchasing-power.md)

## The question

What happens when an agent still has work to do but has spent its last
credit? In this trial, Goose applied the final paid edit to `index.html`.
When its agent loop asked for another inference, the Clear402 provider
in Goose stopped locally with `Inference Credits depleted`. The last
edit remained on disk. No further purchase was submitted.

The trial demonstrated the full spending cycle for one funded agent.
The arcade game still had gameplay issues. A settled inference receipt
establishes the charge for a model response, not acceptance of the work.

## From a bearer token to an empty balance

1. **Fund.** The user issued a single `cashuB` token in OakGate worth
   100,000 Clear Brazil Inference Credits. Goose checked its format,
   credit identity and face value and saved it in its encrypted local
   journal. The previous 1,268 credits were set aside separately and
   excluded from this trial. The OpenRouter key stayed with the operator.
2. **Quote.** Goose selected Qwen3 Coder through Clear402 and OpenRouter.
   The rate was one credit per input token and one per output token.
   The user set a 10,000-credit ceiling per call. The initial Standard
   attempt hit its 2,051-token output limit. Verified cancellation
   released the full reservation at zero charge. That attempt is excluded
   from the settled calls below.
3. **Pay.** In a fresh pass-through session, Goose obtained an unpaid
   quote, saved the request and retry information, then submitted the
   bearer token with the metered request. The token could be worth more
   than the approved charge. The quoted ceiling limited settlement.
4. **Reuse change.** Goose verified the receipt and change, refreshed
   the returned value and saved the replacement token for the next
   purchase. The first three calls built the game. A user request to
   improve it continued with the same remaining allowance.
5. **Deplete.** With 6,415 credits left, Goose limited the last request
   to that amount. Clear402 returned a settled answer with zero change.
   Goose cleared the spent token, recorded a ready balance of zero and
   applied the tool edit. The next inference attempt stopped before
   payment. A new allowance requires a separate funding decision.

## Reconciled receipts

The table combines Clear402 metered usage and charges with a running
balance calculated from the opening allowance. Goose’s local balance
checks confirmed 84,831 after the first assignment and zero after the
revision. Calls 1–3 built the game. Calls 4–13 revised it.

| Call | Input tokens | Output tokens | Credits charged | Credits left |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1,768 | 57 | 1,825 | 98,175 |
| 2 | 1,841 | 4,637 | 6,478 | 91,697 |
| 3 | 6,517 | 349 | 6,866 | 84,831 |
| 4 | 6,958 | 208 | 7,166 | 77,665 |
| 5 | 7,190 | 169 | 7,359 | 70,306 |
| 6 | 7,383 | 404 | 7,787 | 62,519 |
| 7 | 7,813 | 699 | 8,512 | 54,007 |
| 8 | 8,538 | 379 | 8,917 | 45,090 |
| 9 | 8,943 | 240 | 9,183 | 35,907 |
| 10 | 9,208 | 345 | 9,553 | 26,354 |
| 11 | 9,578 | 361 | 9,939 | 16,415 |
| 12 | 9,965 | 269 | 10,000 | 6,415 |
| 13 | 10,260 | 256 | 6,415 | 0 |
| **Total** | **95,962** | **8,373** | **100,000** | **0** |

### Why 104,335 model tokens cost 100,000 credits

At this rate, pass-through charged the least of actual input plus output,
the 10,000-credit per-call ceiling and the remaining allowance.

- **Call 12** used 10,234 model tokens. The per-call ceiling limited
  the charge to 10,000 credits, leaving 6,415.
- **Call 13** used 10,516 model tokens. The remaining allowance limited
  the charge to 6,415 credits, leaving zero.

The gateway operator absorbed the difference of 4,335 credits at the
published rate. This figure measures unbilled usage in credit units.
It does not establish the operator’s upstream cost in dollars.
Pass-through transfers that overrun risk to the operator.

## What the trial taught us

**A per-call ceiling and an assignment budget serve different purposes.**
The initial game cost 15,169 credits. The revision consumed the remaining
84,831. No single charge exceeded 10,000. A user who wants a reserve
for later work should give the task a smaller allowance or enforce a
separate cumulative budget.

**Reading context can dominate the cost.** The ten revision calls used
85,836 input and 3,330 output tokens. Input accounted for 96.3% of model
usage. The same arcade brief in [Taskwell](https://trbouma.github.io/taskwell/milestone-005/)
cost 2,587 credits for one Standard-mode answer. Goose used tools and
multiple turns. The comparison illustrates different workflows and
does not measure equivalent game quality.

**Exhaustion and uncertainty require different actions.** A verified
zero balance can be funded again. A pending payment must first be
recovered or cancelled with verification. The pilot displayed a usage
error at zero. A better interface would show the remaining work,
the final receipt and an explicit top-up action. Resumption after
replenishment was outside this test.

The spending boundary applies to this funded payment path. Bearer
tokens need protection against copying, and file access, network access
and tool permissions require separate controls. This experiment did
not grant Goose a fallback payment source or test multiple subagents.
