# 018 — Funded Software Development

**Proposed reference implementation · Goose Desktop on a Mac mini**

[Visitor overview](../website/milestone-018.md) · [An Allowance for AI](017-an-allowance-for-ai.md) · [Third-party harnesses](015-enabling-funded-agents-in-third-party-harnesses.md) · [Funding Gateway](016-clear402-funding-gateway.md)

## The question for a coding agent

Can a developer give an existing coding assistant three credits to fix a
bug, let it edit and test the code, and know exactly what it spent when it
stops?

[Taskwell](https://taskwell.safebox.dev/) has demonstrated prepaid writing
assignments, change and interrupted payment recovery. Coding adds a second
recovery problem. Suppose a model has been paid to produce a patch and
the computer restarts. The assistant must know both whether the call was
paid for and whether it already applied the patch.

We propose a small fork of [Goose](https://github.com/aaif-goose/goose),
an Apache-2.0 licensed agent with a macOS desktop app. Its
[provider guide](https://goose-docs.ai/docs/getting-started/providers/)
describes custom providers and the importance of tool calling. This makes
Goose a useful test of what Clear402 needs to support beyond plain text.
The integration described here has yet to be built or tested.

## The first assignment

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

## Keep the integration at the provider boundary

Add an opt-in Clear402 provider alongside existing Goose providers. Keep
the fork small enough to compare against upstream and eventually propose
the adapter upstream. Clear402 should have no knowledge of a Goose session,
project directory or shell.

| Component | Responsibility |
| --- | --- |
| Goose Desktop | Select an offer, show balance and task limit, run the agent loop, obtain tool permissions and present the diff. |
| Clear402 provider in Goose | Keep tokens and purchase records private, enforce spending limits across calls, submit requests and save change. |
| Clear402 | Advertise offers, verify payment, dispatch inference and return the response with settlement details. Route funding operations to the selected mint. |
| OakGate and Clear | The sponsor approves the QR transfer in OakGate. Clear receives the payment and handles token operations behind the gateway. |

Use direct HTTPS calls from trusted provider code. A custom base URL alone
cannot replace a spent token, recover a lost reply or enforce an assignment
limit. The adapter needs no customer inference API key, payment MCP server,
Acorn wallet, relay client or direct mint connection. Keep ordinary API-key
providers available as an explicit user choice. Never fall back to one
when prepaid work runs out.

## One purchase at a time

1. **Choose an offer.** Use [model and rate discovery](../website/api-reference/models.md)
   to match the gateway, model, route, price, mint, unit and full keyset.
   Require change support for excess tender. Confirm the model and route
   can handle the intended tools and context before asking for funds.
2. **Fund the balance.** Accept a prepaid token or, where enabled, use the
   [Funding Gateway](../website/api-reference/funding.md) to create a QR,
   check its status and claim the paid amount. Keep claim credentials off
   the screen. Store the verified token outside the project. A top-up
   increases the balance without changing any task limit.
3. **Authorize a step.** Serialize purchases against the same token.
   Count planning, retries that constitute new purchases, summaries and
   background model calls against the same budget. Check the unpaid HTTP
   402 challenge against the approved offer. Stop on price, model or
   credit changes pending fresh approval.
4. **Pay and save.** Persist the exact request, route, tender and retry key
   before sending it. For the [existing change contract](../website/api-reference/chat-completions.md),
   use `X-Cashu`, `X-Clear402-Change` and `Idempotency-Key`. Verify the
   charge and change against the offer. Save the answer and change before
   refreshing the replacement token through Clear402. Save the refresh key
   before use. Exact payment leaves no change.
5. **Act locally.** Record the tool call ID and approval separately from
   the payment. After restart, inspect the working tree and saved result
   before repeating an edit or command. If the outcome is uncertain, pause
   for review. Replaying a payment response must never rerun a command.

A three-credit task limit controls what trusted software authorizes. If
Goose submits a ten-credit token for a one-credit call, all ten credits
are exposed to the recipient until change is recovered. For stricter
isolation, a sponsor can supply only the task amount or the adapter could
first use [gateway splitting](../website/api-reference/funding.md) where
available. Keep the remainder outside the agent's reach.

## What Clear402 still needs

The current [chat endpoint](../website/api-reference/chat-completions.md)
accepts alternating plain-text user and assistant messages, a question of
up to 500 characters and non-streaming replies. A model appearing in
discovery does not establish that Goose can drive it through this API.

| Capability | First compatibility test |
| --- | --- |
| System instructions and larger contexts | Send a bounded source excerpt, instructions and test output without silently truncating them. |
| Structured tool calls | Round-trip a tool schema, call ID, arguments and matching tool result through one supported upstream model. |
| Payment recovery | Bind tool definitions and history to the paid request. Recover the same structured response after a lost reply. |
| Streaming | Start with complete responses if the adapter permits. If streaming is required, define how a disconnect recovers final settlement and change before enabling it. |

Keep these extensions opt-in. Existing text clients and their recovery
records must continue to work unchanged. Start with a recorded, unpaid
Goose request in a disposable project to identify the smallest compatible
request and response format.

## Pilot acceptance criteria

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
  suite unchanged. Publish observed results separately from this proposal.
