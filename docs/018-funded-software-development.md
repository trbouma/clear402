# 018 — Funded Software Development

**Live milestone · Goose built a playable Memory Match game for 3 Inference Credits.**

[Visitor overview](../website/milestone-018.md) · [An Allowance for AI](017-an-allowance-for-ai.md) · [Third-party harnesses](015-enabling-funded-agents-in-third-party-harnesses.md) · [Funding Gateway](016-clear402-funding-gateway.md)

## One assignment, three purchases

A developer loaded a ten-credit token issued in OakGate into the
[Clear402 fork of the Goose CLI](https://github.com/trbouma/goose/blob/3831142a494d59cdb111abdf1d3daf5e89344d4e/CLEAR402.md)
on a Mac. The assignment was to create a complete browser game in a single
`index.html` file using HTML, CSS and JavaScript, without installing dependencies.

Goose used Mistral Small 3.2 24B through OpenRouter on Clear402's
`inference-mistral` route. The offer was one Clear Brazil Inference Credit
per model completion. The developer approved local tools and played the
finished game in a browser.

[![Goose started with 10 Inference Credits. Clear402 returned 9 after the file request, 8 after the game code and 7 after the explanation.](../website/assets/goose-memory-match.svg)](../website/assets/goose-memory-match.svg)

[Open the full-size Memory Match diagram](../website/assets/goose-memory-match.svg)

| Call | Model response | Credits presented | Charged | Change |
| --- | --- | ---: | ---: | ---: |
| 1 | Requested a shell command to create the empty file | 10 | 1 | 9 |
| 2 | Generated the game and requested a write to `index.html` | 9 | 1 | 8 |
| 3 | Received the successful write result and explained the game | 8 | 1 | 7 |

The three settled Clear402 purchases matched the two tool calls and final
answer in the Goose session. Goose reported **7 credits available** with
no purchase pending. Each row uses the previous row's change. Only the
charges add up to the cost of the assignment.

The game has a 4×4 grid of eight matching pairs, a move counter, a timer
and a restart button. Running it locally incurs no further inference charge.
The three-credit total measures this build. It excludes earlier brainstorming
and gives no guarantee about the number of calls another assignment will take.

## How the provider handled payment

1. **Load the allowance.** The CLI accepted a single `cashuB` token via
   standard input and stored it in an encrypted local journal protected
   by the macOS Keychain. The pilot accepts 1–10 credits shared across
   sessions in the profile. The token stayed outside the prompt and project.
2. **Check the offer.** [Discovery](../website/api-reference/models.md)
   lists prices. The provider checked the unpaid HTTP 402 challenge for
   `POST /v1/chat/completions?route=inference-mistral` against the selected
   model, price and credit identity before paying.
3. **Buy one response.** The provider saved the request, token and retry
   key before submitting `X-Cashu`, `X-Clear402-Change` and `Idempotency-Key`.
   The [coding API](../website/api-reference/chat-completions.md#coding-conversations)
   carried system instructions, tool definitions and conversation history.
4. **Save the change.** The provider verified settlement, saved the answer
   and change, and refreshed the replacement token through the
   [Funding Gateway](../website/api-reference/funding.md). The refreshed
   token funded the next call. Exact payment leaves no change.
5. **Run tools locally.** Goose handled approvals and file operations.
   Returning a tool result to Mistral for another response incurred another
   purchase. Automatic session titles were disabled for Clear402 sessions
   to avoid spending credits on a background call.

Clear402 handled the upstream OpenRouter credentials. The developer needed
no personal inference API key. The provider used HTTPS directly, without
an Acorn wallet, relay client, payment MCP server or direct mint connection.

## What the failed attempts taught us

An earlier HTTP 413 rejected the unpaid request before payment. Two HTTP
502 failures left the allowance reserved because the client could not tell
whether settlement had occurred. In each case verified cancellation checked
for settlement and confirmed the proofs were unspent before releasing the
reservation. The balance returned to ten credits with zero charge each time.

A gateway error alone never authorizes reuse of a token. When the outcome
is uncertain, keep the reservation and recover the same purchase or request
verified cancellation. Local restart tests also recovered a saved tool call
and its change. Recovering a model response does not establish whether a
local command ran. Inspect the working tree before repeating an edit.

## What the allowance controls

The live CLI could spend the full ten credits. Three was the observed cost,
not an enforced task limit. Each purchase exposed the entire remaining
token to the gateway until change was recovered. To limit exposure, fund
only the amount the agent may spend. A future adapter could use
[gateway splitting](../website/api-reference/funding.md) to isolate a
smaller task allowance. Tool permissions remain a separate decision.

## Future desktop scenario — give a bug its own budget

Continue the moon lander game from [017](017-an-allowance-for-ai.md).
The player has ten Inference Credits left and gives Goose a three-credit
limit for one bug.

> A gentle landing scores a point on every frame. Make it count once per
> landing. Add a test that proves taking off and landing again still works.

Assume a zero-fee offer at one credit per model call. This is an
illustrative run. A real agent may need more calls, including requests to
decide which file to inspect.

| Model response | Local action after approval | Balance | Task budget left |
| --- | --- | ---: | ---: |
| Propose a regression test | Run it and observe the score climbing while parked | 9 | 2 |
| Propose a patch | Award a point on touchdown and run the tests | 8 | 1 |
| Explain the diff and test results | Show the player what changed | 7 | 0 |

Running local tests costs no inference credits. Sending their output back
to a model is another purchase. If the tests still fail after the third
call, show the failing test, preserve the diff and stop. The player can
edit the game or approve a new budget. A paid answer carries no guarantee
that the bug is fixed.

## Next validation steps

- Demonstrate a QR top-up and show the model, rate, available credits and
  task cap before the first paid call.
- Reproduce the bug, inspect the proposed diff and prove that one landing
  scores once and a second landing scores again.
- At the sample rate, reconcile ten credits to seven after three purchases.
  Verify a fourth call is blocked even after a restart or top-up.
- Interrupt once after payment and once after applying a patch. Resume the
  original purchase within its recovery window. Verify one charge and one
  edit. Keep uncertain funds reserved for reconciliation.
- Confirm that prompts, logs, project files and tool subprocesses cannot
  access bearer tokens. Restrict tools to an isolated workspace and
  require separate approval for commands and network access.
- Run an existing API-key workflow and the Clear402 text payment regression
  suite unchanged. Report these results separately from the CLI run.
