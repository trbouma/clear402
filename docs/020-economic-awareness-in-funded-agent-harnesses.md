# 020 — Economic Awareness in Funded Agent Harnesses

**Architecture brief · API-first integration design informed by live Goose trials**

[Visitor overview](../website/milestone-020.md) · [007 · Agent SDK](007-clear402-agent-sdk-and-agent-harness-integration.md) · [009 · Architectural boundary](009-funded-agent-harness-integration-and-autonomous-task-execution.md) · [019 · Metered inference](019-metered-inference-and-usage-based-settlement.md)

**Give the agent a token. Let it do its work. Give it back the change.**

## What changed in Goose?

The main integration point was the provider. Goose could keep its ordinary
planning and tool execution loop. Instead of reusing a static provider
API key, the Clear402 provider holds a Cashu token whose possession conveys
purchasing power. After settlement it stores the replacement token in
the encrypted journal and uses that change for the next call.

In the follow-up Bitcoin Savings Dashboard session, Goose began with
1,571 Inference Credits. Clear402 recorded eight Mistral Small calls
through OpenRouter at one credit each. Goose reported **1,563 available**
and no pending payment. The generated JavaScript failed a browser check.
This demonstrated repeated payments with change while leaving verification
of the delivered work to the harness and user.

The payment adapter still needs to verify terms, reserve funds and recover
interrupted calls. A metered offer varies the charge with actual usage.
The agent can keep the same workflow under either pricing policy.

## Economic awareness is optional

Clear402 should offer the same developer experience as an API key with
**immediate economic feedback**. At the point where the harness asks for
a completion, the developer should be able to keep the same messages,
tools and task loop. Each settled purchase tells the client how much it
spent and returns any remaining value from the tender as spendable change.

A typical API key identifies an account. Providers may report usage or
deduct prepaid funds immediately. With Clear402 the client holds the funds
for the next call. It can show “1 credit spent · 1,571 returned” without
querying a separate billing account. The change describes this payment,
not the total across other tokens.

**Default behavior.** A trusted HTTP client applies preconfigured spending
limits, verifies settlement and saves change. The harness uses the answer
as usual. If the request cannot fit, the app can report the budget limit
and pause. No model reasoning about prices is required.

**Optional behavior.** A harness can use the same feedback to save credits
for testing, shorten a conversation or choose a smaller next step.
The Goose experiments below explore this choice.

API-key simplicity is a design goal for the developer requesting a
completion. A Cashu token cannot simply replace a static key in an
unmodified client. The payment and recovery obligations below still apply.

## Live standard mode test — Bitcoin savings calculator

We gave [Goose 1.65.0 with the Clear402 provider](https://github.com/trbouma/goose/commit/52d9c7da39857526b4b0f0f2b9f635d5a8bdb6bb)
a single assignment. Generate a self-contained HTML page that converts
daily savings in satoshis and a number of years into totals in sats and BTC.
**Mistral Small 3.2 24B through OpenRouter returned the source in one
paid turn for one Inference Credit.**

The 1,572 credits left from the Memory Match experiment below funded this
run. An earlier DeepSeek attempt returned a provider error. We verified
cancellation at zero charge before selecting Mistral. We raised the
`inference-mistral` maximum tender from 1,000 to 10,000 so the route could
accept the existing token. Its fixed price stayed at one credit per call.

| Verified step | Inference Credits |
| --- | ---: |
| Goose balance before the Mistral call | 1,572 |
| Clear402 settled charge | 1 |
| Change refreshed and available in Goose | 1,571 |

We ran Goose with `GOOSE_CLEAR402_CONTEXT_POLICY=standard`, no tools and
a single turn. Goose checked the offer, paid, verified the receipt and
saved the refreshed change. Beelink showed a settled one-credit receipt
for the Inference Credit unit and no pending answers.

We saved the returned HTML locally, tightened input validation, adjusted
the layout and condensed the file to 59 lines. Chrome checks at 320 and
1,280 pixels covered live conversions and invalid inputs. These local
steps required no further inference purchases.

This run demonstrates the ordinary payment loop. The app could use the
previous change across providers without estimating token costs or
rewriting its conversation. The optional credit-aware policy applies
to metered DeepSeek requests. This fixed-price run did not exercise
automatic renewal or compare model reliability.

## Start with the HTTP API

A funded agent needs a way to buy its next answer. Its harness already
knows how to choose a task, assemble context and run tools. Clear402
should make paying for that answer possible in any language over HTTPS,
with no required SDK, local proxy or direct mint connection.

```text
Harness                                     Clear402
  Request a quote with a spending limit  ──────→
  Terms and affordable output limit      ←──────
  Same request + quote + token + retry key ────→
  Answer or tool call + receipt + change ←──────
  Save change, then continue the work
```

This is the metered flow. A fixed-price service quotes a known price.
A metered service quotes a ceiling and settles against actual usage.
For either kind of offer with change, the next purchase starts with the
replacement token. Keep bearer value in trusted client storage, outside
the model's messages, tool arguments and logs.

The [direct integration described in 015](015-enabling-funded-agents-in-third-party-harnesses.md)
is the baseline. An SDK can package the HTTP exchange and local recovery.
A proxy can adapt compatible applications. Both are optional.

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

Before spending, the harness can request an unpaid quote for the current
thread. If the answer would be too short, try a concise handoff under the
same ceiling. Keep enough evidence to verify the result. If neither fits,
pause or finish locally. Recover any pending purchase first.

A future Clear402 offer could price cached input separately after checking
provider reporting and actual charges. Budget for a cache miss unless the
quote guarantees a discount. Apply agreed savings at settlement using
verified usage. The harness needs the accepted Clear402 terms, not the
upstream provider's billing rules.

## Who owns each decision?

| Participant | Responsibility |
| --- | --- |
| Sponsor | Fund the agent and approve providers, credits and spending limits. |
| Harness | Choose the next step, select context, approve tools and check results. Optionally adapt the plan to remaining funds. |
| Trusted HTTP client in the harness or an optional adapter | Enforce the sponsor's limits, protect the token, verify settlement and recover interrupted purchases. |
| Clear402 | Quote the request, calculate affordable output, obtain inference, settle the charge and return the result and any change. |
| Mint | Validate proofs and prevent double spending. |

## Implementing the payment loop today

For the [metered coding pilot](../website/api-reference/chat-completions.md),
one purchase normally takes two HTTP requests. The trusted client can check the
unpaid quote against configured limits before exposing a bearer token.

1. **Ask for terms.** Send the conversation to the selected
   `POST /v1/chat/completions` route with `max_charge`, without funds or
   a retry key. Limit the ceiling to the available balance, remaining
   assignment allowance and per-step cap. Check the HTTP 402 quote against
   the approved model, asset, rates, expiry, tender limit and ceiling.
   Inspect `max_tokens` to see how much room remains for an answer.
2. **Pay once.** If the request fits, reserve the token and durably save
   the exact request, quote, private retry key and token against a stable
   step ID. Repeat the request with `X-Cashu`, `X-Clear402-Metered` and
   `Idempotency-Key`. Clear402 receives the entire token. In the game
   example, the agent sent 1,791 credits while authorizing at most 600.
3. **Save the result.** Require settled status and matching terms.
   Verify the charge from reported usage against the accepted rates and
   ceiling. Check that the amount sent equals charge plus change. Validate
   `payment.change_token` for any positive change against the expected asset and
   amount. Record the result and replace the old token atomically. With
   zero change, retire the spent token and leave the balance empty.
4. **Continue or recover.** Use the answer or check the proposed tool call
   only after settlement. Track tool effects separately so replay cannot
   repeat a file edit. If a paid response is lost, keep funds reserved and
   retry the original request unchanged with the same key. Release them
   only after verified cancellation. Pause for review on conflicting evidence.

The gateway already limits output to fit a metered ceiling and can return
`unsupported_budget` before payment. An unpaid refusal leaves the token
available. A timeout after submission does not establish that fact.

## Proposed improvement to the unpaid challenge

When a request will not fit, provide a suggested input budget for a useful
answer at the approved ceiling. A harness could then shorten context or
ask for more funding without recreating the pricing algorithm. The client
would still verify the actual quote and receipt. Any changed conversation
requires a fresh quote. This guidance is a proposal, not a new endpoint.

## Optional local OpenAI-compatible proxy

A compatible harness could send a supported `POST /v1/chat/completions`
request to a local endpoint. The proxy would map the selected model to an
approved offer, use the same HTTP contract and return the completion or
a structured error. The proxy would protect the balance and store change.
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
  the original purchase and retry key before spending. If a client cannot preserve that
  ID, disable automatic retries and pause ambiguous requests for review.
  Identical prompts can represent separate purchases.
- **Compatibility limits.** Start with supported non-streaming requests.
  Reject unsupported features before payment. A generic client may only
  be able to display a budget error. Automatic context renewal requires
  cooperation from the harness.

## What the harness should carry forward

With the [optional credit-aware policy](https://github.com/trbouma/goose/blob/52d9c7da39857526b4b0f0f2b9f635d5a8bdb6bb/CLEAR402.md#automatic-context-renewal-credit-aware-only) enabled for metered DeepSeek,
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
The next proposed step is to test richer unpaid budget guidance with
Goose and Taskwell using ordinary HTTP. No Rust library is required.
The local proxy remains a compatibility proposal.

Measure the cost of a **verified assignment**. Track total settled credits,
the number of calls, repeated reads, renewal attempts, available change and
whether a human had to finish the work. Compare equivalent tasks with and
without renewal. Test interrupted payments separately from exhausted context.
The goal is a harness that can make useful progress within its allowance
without teaching every application how to recover a payment.
