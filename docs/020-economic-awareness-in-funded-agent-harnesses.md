# 020 — Economic Awareness in Funded Agent Harnesses

**Architecture brief · SDK-first integration proposal informed by live Goose trials**

[Visitor overview](../website/milestone-020.md) · [007 · Agent SDK](007-clear402-agent-sdk-and-agent-harness-integration.md) · [009 · Architectural boundary](009-funded-agent-harness-integration-and-autonomous-task-execution.md) · [019 · Metered inference](019-metered-inference-and-usage-based-settlement.md)

## The decision behind the next call

**The SDK should tell the harness what it can afford. The harness should decide what work is worth buying.**

An API key usually identifies an account the provider can bill. A harness can
track costs, enforce a budget and shorten conversations under that arrangement.
The provider normally keeps the balance and accounts for each charge.

In a direct Clear402 purchase, the caller presents a bearer token. The returned
change may be the only funds available for the next step. A sponsor can hand
over a finite allowance without giving the agent access to a larger account.
That puts responsibility for protecting and recovering the working balance in
the calling application. Every harness should be able to reuse that payment
logic, regardless of how it plans work.

## Start with the SDK

For a new integration, embed the Clear402 Agent SDK in the trusted part
of the harness. Fund a working balance once, then use a familiar Chat
Completions call for each step. The harness supplies a stable purchase ID
and a spending ceiling. The SDK should handle price checks, payment,
change and recovery. The model never needs the bearer token.

For an existing harness that can change its OpenAI-compatible endpoint
but cannot embed the SDK, an optional local proxy could make those same
SDK calls on its behalf. Both paths use the same payment implementation.

```text
Preferred    Harness → embedded SDK → Clear402 gateway → inference provider
Optional     Harness → local OpenAI-compatible proxy
                              └─ SDK → Clear402 gateway → inference provider
```

The direct HTTPS contract remains available to callers that implement
payment themselves. The SDK packages that contract for reuse. A proxy
would be a local client adapter, with no new hosted account or broker.

## A game with stars but no rating logic

The [Goose fork](https://github.com/trbouma/goose/tree/feature/clear402-provider)
used DeepSeek V4.1 Flash 1017 through Numes BTC at the
[100× coding rates](../website/deployment.md#whole-credit-coding-experiment).
The task was to add a one-to-three-star victory rating to Memory Match.
Goose had written the HTML and animation styles. It still needed JavaScript
to award stars by move count and reset the display.

| Stage | Inference Credits charged | Available afterward |
| --- | ---: | ---: |
| Start with change from the preceding assignment | 0 | 5,313 |
| Inspect the game and make two edits | 3,522 | 1,791 |
| Stop locally when the next request cannot fit | 0 | 1,791 |
| Request only the missing function in a fresh, tool-free turn | 219 | 1,572 |

The configured per-call limit was 2,000 credits. The remaining 1,791 set
the effective ceiling. The original conversation exceeded the conservative
input bound before any payment was submitted for that turn. No reservation
needed cancellation.

For the fresh request we supplied the existing element IDs, CSS classes,
rating thresholds and reset behavior. We set a 600-credit maximum.
The model used 809 input tokens and 345 output tokens. At 100,000 and
400,000 credits per million respectively, the bill was
`ceil((809 + 4 × 345) / 10) = 219` whole credits. The 1,791-credit
payment token yielded 1,572 in change. The full assignment consumed
**3,741 credits**. We integrated the function locally and ran ten simulated
games, including the 12/13 and 18/19 move boundaries.

**The live handoff was manual.** The subsequent
[automatic renewal implementation](https://github.com/trbouma/goose/commit/84690d166d5d6eb72c326ab348f388fbfb852899)
used synthetic credits in regression tests. A simulated 1,791-credit case
left room for 1,024 output tokens after renewal. The experiment does not
establish the cost of the rejected request or guarantee autonomous completion.

## Prompt caching and the cost of keeping context

A coding agent often sends the same instructions, tools and earlier messages
with each new turn. **Prompt caching** lets a provider reuse computation for
a matching beginning of the request. The repeated text still occupies context
and counts toward the current Clear402 input charge.

The operator's Numes BTC dashboard showed eight completed DeepSeek V4.1
Flash 1017 calls routed through PayPerQ. In the sample below, cached tokens
are a subset of input. The final column applies the experimental 100× rate
to each row, rounding up once per call.

| Call | Input | Of which cached | Output | Displayed sats | Calculated credits |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 3,833 | 2,020 | 476 | 2 | 574 |
| 2 | 2,832 | 2,224 | 99 | 1 | 323 |
| 3 | 3,134 | 2,702 | 75 | 1 | 344 |
| 4 | 3,701 | 3,004 | 279 | 1 | 482 |
| 5 | 3,542 | 2,872 | 69 | 1 | 382 |
| 6 | 3,863 | 3,412 | 105 | 1 | 429 |
| 7 | 4,074 | 3,542 | 121 | 1 | 456 |
| 8 | 809 | 130 | 345 | 1 | 219 |
| **Total** | 25,788 | 19,906 | 1,569 | 9 | 3,209 |

Across the eight calls, **19,906 of 25,788 input tokens (77.2%)** were
reported as cached. That leaves 5,882 uncached input tokens. The 809-token request matches the manual handoff
by token counts. The dashboard sample alone cannot establish which other
calls belong to the assignment.

Keep three measurements separate.

- **Provider cost.** The displayed amounts add to 9 sats. These figures
  alone cannot establish the underlying billing precision or a cache discount.
- **Modeled price.** The eight rows would cost 3,209 Inference Credits at
  the published experimental rates. A cached input token has the same
  price as any other input token under those terms.
- **Assignment cost.** The Goose balance fell by 3,741 credits. Reconcile
  individual purchases with provider calls before estimating margins.
  The sample does not establish a credit-to-sat conversion rate.

### When should the harness renew context?

Keeping a stable prefix may preserve provider reuse. Replacing it with a
short handoff can reduce the quoted maximum and leave room for a useful
answer, but may lose cache reuse or force another file inspection.
The game trial showed that a smaller request fit the allowance. We never
sent the oversized turn, so we cannot measure what caching would have saved.

Under the proposed SDK-first design, the harness can ask the SDK to assess
two candidates locally before paying. Compare the current thread and a
short handoff with the same output budget. Keep the evidence needed for
verification. If only the handoff fits, use it when it preserves that evidence.
If neither fits, pause or finish locally. Recover any pending purchase first.

A future Clear402 offer could price cached input separately. First verify
that upstream usage reports are reliable and check actual charges. The SDK
should budget for a cache miss unless the quote guarantees a discount.
Apply any agreed savings at settlement using verified usage. The harness
should never have to reproduce a provider's billing rules.

## Who owns each decision?

| Responsibility | Owner | Reason |
| --- | --- | --- |
| Approve the allowance, providers, assets and spending limits | Sponsor or user | The sponsor decides how much value to put at risk and when to replenish it. |
| Select a model, plan steps, allocate a task budget and approve tool use | Harness | Only the application knows the goal, local permissions and success criteria. |
| Discover and validate offers, estimate affordability and enforce approved limits | Client SDK or equivalent trusted adapter | The same price arithmetic and policy checks apply across harnesses. |
| Choose which evidence to retain, shorten or reread | Harness | A line of source code may matter more than an entire earlier answer. |
| Reserve funds, journal a purchase, verify the receipt and protect change | Client SDK or equivalent trusted adapter | Funds must survive interruption independently of the conversation. |
| Quote the exact request, dispatch inference, settle and replay results | Clear402 gateway | The gateway binds the accepted terms to the purchase and reports actual usage. |
| Validate proofs and prevent double spending | Mint | The mint determines whether the presented value is spendable. |

The harness supplies the authorized ceiling for a step. The trusted client
enforces it even if the model suggests spending more. Only the harness can
decide to reserve some of the assignment budget for later verification.
A per-call ceiling alone does not limit the total cost of a many-turn task.

## What the SDK should expose

The following is a **proposed contract**, not a set of released Python methods.
It extends the [direct integration approach in 015](015-enabling-funded-agents-in-third-party-harnesses.md).

1. **Assess a candidate request without spending.** Given the proposed
   messages, tools, model and limits, return the available amount, pending
   status, approved asset, rate version, effective ceiling, input bound and
   estimated room for output. Keep the payment token private. Distinguish
   an unaffordable request from an unsupported offer or a pending purchase.
2. **Let the harness choose.** It may narrow the task, retain fewer tools,
   produce a handoff, use local work, ask for funding or stop. Assess any
   revision again. A shorter prompt is a different request.
3. **Purchase the approved step.** The harness saves a stable step ID.
   The SDK obtains and verifies the actual gateway challenge, checks the
   route, mint, unit, keyset, rate, fees, tender and ceiling, and durably
   records the request and recovery information before submitting funds.
4. **Return a verified result.** Provide the answer or proposed tool call,
   usage, actual charge and spendable balance once reconciled. The harness
   decides whether to execute a tool and records its local effects.
5. **Recover independently.** Resume an unresolved purchase using the
   original terms, body and retry key. Return a cached result when available.
   Release reserved funds only after verified cancellation. Replaying a
   receipt must never automatically repeat a local file edit or shell command.

An assessment is an estimate. A quote authorizes a maximum. A receipt
records the charge. The sponsor should also understand how much is sent.
In the final turn the gateway handled a token worth 1,791 credits even
though the authorized charge was capped at 600. The SDK should expose
both figures to the trusted application.

### What the harness needs to handle

| SDK outcome | Harness action |
| --- | --- |
| Completed | Use the verified response and record any tool effects against the step. |
| Context reduction required | Narrow the request and reassess it before sending funds. |
| Funding required | Pause and ask the sponsor for more credits or finish with local work. |
| Payment pending | Resume the original purchase before planning another paid step. |
| Review required | Preserve the journal and surface the problem. Do not retry automatically. |

These are proposed outcomes for a common interface. They let the harness
respond to budget pressure without parsing Cashu proofs, calculating mint
fees or implementing a payment state machine.

## Optional local OpenAI-compatible proxy

A compatible harness could send a supported `POST /v1/chat/completions`
request to a local endpoint. The proxy would map the selected model to an
approved offer, call the SDK and return the completion or a structured
error. The SDK would protect the working balance and store the change.
Tool approvals, execution and context selection stay in the harness.

Changing a base URL alone is sufficient only when the client's request
format, tool semantics and retry behavior match the adapter. Check these
conditions before enabling spending.

- **Local authorization.** Restrict access to the intended process or
  user. A loopback address alone cannot identify an authorized caller.
  Prefer an OS-protected socket where supported. For local HTTP, require
  an access control such as a per-session secret and reject untrusted
  browser origins. A dummy API key provides no protection.
- **Budget isolation.** Bind each authorized client to its own policy and
  balance. Keep gateway addresses and limits under trusted configuration.
  Never forward local credentials or return payment tokens in model text.
- **Retry safety.** Persist the mapping from a stable client step ID to
  the SDK purchase ID before spending. If a client cannot preserve that
  ID, disable automatic retries and pause ambiguous requests for review.
  Identical prompts can represent separate purchases.
- **Compatibility limits.** Start with supported non-streaming requests.
  Reject unsupported features before payment. A generic client may only
  be able to display a budget error. Automatic context renewal requires
  cooperation from the harness.

## What the harness should carry forward

In the [Goose pilot](https://github.com/trbouma/goose/blob/feature/clear402-provider/CLEAR402.md#automatic-context-renewal),
ordinary trimming comes first. If fewer than 512 output tokens would fit
(or a smaller requested reply), the harness can replace older completed
exchanges with a local handoff. It can also try this at gateway size limits.
The threshold is a Goose policy. A device buying a short fact might need
far less room.

> **Completed** — The victory screen has three star elements and animation styles.
>
> **Remaining** — Award three stars through 12 moves, two through 18 and one thereafter. Clear the rating on restart.
>
> **Verify** — Test 12, 13, 18 and 19 moves. Preserve the existing score and personal best.

This illustrates the information a useful handoff conveys. A tool
confirmation establishes that a file changed. It cannot establish that
the game works. Preserve the original user instructions, relevant constraints
and latest tool results. Keep bearer tokens, retry keys and journal contents
out of model context. A locally generated handoff requires no separate
inference purchase, but its text counts toward the next input bill.

## What exists and what to validate next

The [experimental Python SDK](../sdk/README.md) already supports approved
fixed-price text and decision purchases, encrypted local storage, change
and recovery. The Rust Goose fork implements metered coding directly.
The proposed next step is to implement metered assessment, coding
purchases and recovery in the SDK. Validate the contract against the
Goose trials and Taskwell before adding a proxy for clients that need it.
Neither the metered Python interface nor the local proxy ships today.

Measure the cost of a **verified assignment**. Track total settled credits,
the number of calls, repeated reads, renewal attempts, available change and
whether a human had to finish the work. Compare equivalent tasks with and
without renewal. Test interrupted payments separately from exhausted context.
The goal is a harness that can make useful progress within its allowance
without teaching every application how to recover a payment.
