# 023 — The Complete Lifecycle of a Funded Agent

**Goose spent two allowances on an arcade game. In a separate session,
it built [The Curious Corner](#the-curious-corner) for 11,200 Inference
Credits. The user [returned the remaining 88,800 to OakGate](#returning-unused-credits-to-oakgate)
by cashing out Goose’s balance as a Bech32m token.**

[Visitor overview](../website/milestone-023.md) · [018 · Funded software development](018-funded-software-development.md) · [019 · Metered inference](019-metered-inference-and-usage-based-settlement.md) · [020 · Harness economics](020-economic-awareness-in-funded-agent-harnesses.md) · [022 · Funded subagents](022-funded-subagents-and-the-distribution-of-purchasing-power.md)

## The question

What happens when an agent still has work to do but has spent its last
credit? In this trial, Goose applied the final paid edit to `index.html`.
When its agent loop asked for another inference, the Clear402 provider
in Goose stopped locally with `Inference Credits depleted`. The last
edit remained on disk. Goose made no further purchase until the user
provided a new token and asked it to continue.

The user replenished the allowance while the CLI stayed open. The
conversation continued with its existing history. Every subsequent
call reached the 10,000-credit ceiling, including the first call
after the top-up.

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

### First allowance · Build and improve the game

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

## Live replenishment in the same session

After the first verified zero balance, the user issued another
100,000 Clear Brazil Inference Credits in OakGate. The funding command
loaded the new bearer token into the existing Goose profile. The user
entered `/balance` in the open CLI and saw 100,000 available. This was
a manual top-up from zero. No automatic refill, credential change or
new conversation was required.

The user asked Goose to repair the start screen, collision detection,
enemy formations and frame timing in the existing game. Goose resumed
work in the same session against the same file, with Qwen3 Coder,
pass-through pricing and the original per-call ceiling.

### Second allowance · Resume and repair

| Call | Input tokens | Output tokens | Credits charged | Credits left |
| ---: | ---: | ---: | ---: | ---: |
| 14 | 10,689 | 57 | 10,000 | 90,000 |
| 15 | 11,353 | 49 | 10,000 | 80,000 |
| 16 | 12,001 | 151 | 10,000 | 70,000 |
| 17 | 12,176 | 185 | 10,000 | 60,000 |
| 18 | 12,385 | 168 | 10,000 | 50,000 |
| 19 | 12,842 | 48 | 10,000 | 40,000 |
| 20 | 12,981 | 47 | 10,000 | 30,000 |
| 21 | 13,154 | 253 | 10,000 | 20,000 |
| 22 | 13,433 | 222 | 10,000 | 10,000 |
| 23 | 13,944 | 56 | 10,000 | 0 |
| **Total** | **124,958** | **1,236** | **100,000** | **0** |

The first and last settlements in this round were 90 seconds apart.
On call 23, Goose recorded 13,944 input and 56 output tokens, matching
Clear402’s final receipt. The local balance showed zero and the next
attempt stopped with `Inference Credits depleted` again.

Comparing `index.html` with the pre-top-up backup showed six changed
lines affecting collision bounds, dimensions and spawn position.
JavaScript syntax passed. The start-screen, formation and frame-timing
repairs remained unfinished.

### What carried forward

| Work | Calls | Input tokens | Output tokens | Credits charged |
| --- | ---: | ---: | ---: | ---: |
| Initial build | 3 | 10,126 | 5,043 | 15,169 |
| First revision | 10 | 85,836 | 3,330 | 84,831 |
| Resumed repairs | 10 | 124,958 | 1,236 | 100,000 |
| **Both allowances** | **23** | **220,920** | **9,609** | **200,000** |

At the published rate, the second round used 126,194 credits’ worth of
inference. The ceilings left 26,194 unbilled. Across both allowances,
230,529 model tokens resulted in 200,000 credits charged and 30,529
credits’ worth of unbilled usage. The receipts establish the customer
charge. They do not reveal the operator’s upstream bill.

## The Curious Corner

What happens when the provider charges only for what the model writes?
The user started a fresh Goose session in an empty project folder with
100,000 Clear Brazil Inference Credits from OakGate. The assignment was
to build **The Curious Corner**, a playful personal homepage in a single
offline HTML file. Goose completed the assignment in two paid calls to
Qwen3 Coder through Clear402 and OpenRouter.

### Rate discovery and settlement

Goose discovered the `metered-v2` offer and checked each unpaid quote
against it. Clear402 set both uncached and cached input to zero and
output to 4,000,000 credits per million tokens. In pass-through mode,
each call cost the least of four times its output count, the 10,000-credit
ceiling and the available balance. Goose used the saved terms to verify
each charge and the value of the returned change.

| Call | Input | Cached subset | Output | Credits charged | Credits left |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 1,857 | 0 | 4,371 | 10,000 | 90,000 |
| 2 | 6,267 | 6,208 | 300 | 1,200 | 88,800 |
| **Total** | **8,124** | **6,208** | **4,671** | **11,200** | **88,800** |

The first reply priced at 17,484 credits before the ceiling. Clear402
limited settlement to 10,000, leaving 7,484 credits of usage unbilled.
Goose used the 90,000 credits in change for the second call. Its 6,208
cached and 59 uncached input tokens cost zero. The 300 output tokens
cost 1,200 credits.

Both Clear402 receipts on Beelink showed completed settlement. Their
token totals matched the Goose session counters. The user confirmed
`88800 Inference Credits available` with `/balance` in Goose.

### What changed the price?

At the earlier one-credit rate for every input and output token, these
same two calls would have cost 6,228 and 6,567 credits, or **12,795**
in total. Neither would have reached the ceiling. Under output-only
pricing the first call cost more and the second cost less. Without the
ceiling, output alone would have cost **18,684** credits. The ceiling
explains why the final bill fell below 12,795.

This calculation holds usage fixed. The homepage and arcade game were
different assignments, so their totals cannot isolate the effect of
starting a fresh session. The operator still bears upstream input costs
and any usage above the ceiling.

## Returning unused credits to OakGate

The Curious Corner trial closed with **100,000 credits funded = 11,200
spent on inference + 88,800 returned to the wallet**. Clear402 settled
two model calls. The cash-out moved the remaining value directly from
Goose to OakGate without a third inference request.

1. **Reserve and copy.** With no payment or change refresh pending,
   the user ran `goose clear402 cash-out`. Goose marked the entire balance
   as pending in its encrypted journal before copying the Bech32m
   (`cashub1…`) Credit Key to the Mac clipboard. Goose had zero available
   to spend, but the user could still recover the token.
2. **Redeem.** The user pasted the token into OakGate, reviewed the amount
   and mint, and accepted it. OakGate exchanged the proofs at Clear Brazil
   and recorded the incoming credits in the wallet.
3. **Reconcile.** Clear Brazil’s swap and OakGate’s acceptance matched on
   credit identity, amount and timing. Goose still reported 88,800 pending
   cash-out when the two records were checked.
4. **Close.** After redemption, `goose clear402 balance` reported
   `0 Inference Credits available` twice, with no pending cash-out.
   The last paid turn still showed 1,200 credits.

| Record | Verified result |
| --- | --- |
| Clear Brazil · 28 December 2026, 20:24:23 UTC | One swap for Inference Credits (`cmu-008057f10479383f`). Eight input proofs totalled 88,800 credits. Eight signed outputs totalled the same amount. |
| OakGate on Beelink · 20:24:25 UTC | One incoming acceptance for 88,800 credits. The wallet received the full amount with zero fee. |
| Goose · after cash-out | Zero available and no pending withdrawal. |

### Recovering a cash-out

If copying fails, repeat `goose clear402 cash-out`. For a wallet that
expects the original encoding, use `goose clear402 cash-out --format cashuB`.
Both formats carry the same proofs. Copying again creates no new value.
Keep both representations private and redeem only once.

Only run `goose clear402 confirm-cash-out` after the wallet confirms
redemption. This command removes the local token on the user’s instruction.
Goose does not independently check the mint. If the outcome is uncertain,
leave the cash-out pending and check the wallet’s transaction history.

## What the arcade trial taught us

**A per-call ceiling and an assignment budget serve different purposes.**
The initial game cost 15,169 credits. The revision consumed the remaining
84,831. No single charge exceeded 10,000. A user who wants a reserve
for later work should give the task a smaller allowance or enforce a
separate cumulative budget.

**Replenishment preserves context.** The first revision took ten calls and used
85,836 input and 3,330 output tokens. Input accounted for 96.3% of model
usage. After replenishment, that share rose to 99.0%. Input alone
exceeded the per-call ceiling on all ten resumed turns. At these rates
each turn therefore cost the full 10,000 credits, even when the model
returned just 47 tokens. Counts include instructions, conversation,
tool definitions and tool results. The receipts do not separate these
components or measure how much history could safely be omitted.

**Offer a context choice at top-up.** Keep the existing conversation
when the next step depends on it. For a bounded repair, offer a fresh
session with a short handoff listing changed files, verified progress,
unresolved defects and the next acceptance check. Preserve the project
files and payment journal independently of that choice. A useful
comparison would start from the same saved file and repair prompt, use
the same rates and tools, and measure credits per verified fix. This
trial did not run that comparison.

The same arcade brief in [Taskwell](https://trbouma.github.io/taskwell/milestone-005/)
cost 2,587 credits for one Standard-mode answer. Goose used tools and
multiple turns. The comparison illustrates different workflows and
does not measure equivalent game quality.

**Exhaustion and uncertainty require different actions.** A verified
zero balance can be funded again. A pending payment must first be
recovered or cancelled with verification. The pilot displayed a usage
error at zero. A better interface would show the remaining work,
the final receipt and an explicit top-up action. A top-up should show
the recent cost per turn so the user can decide whether to keep the
current context before authorizing more work.

The spending boundary applies to this funded payment path. Bearer
tokens need protection against copying, and file access, network access
and tool permissions require separate controls. This experiment did
not grant Goose a fallback payment source or test multiple subagents.
