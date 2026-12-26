# 015 — Enabling Funded Agents in Third-Party Harnesses

**Preferred approach · Direct token payment over HTTPS**  |  **Reference implementation · Taskwell**

[Visitor overview](../website/milestone-015.md) · [Agent SDK](../sdk/README.md) · [Architectural boundary](009-funded-agent-harness-integration-and-autonomous-task-execution.md) · [Provider offer](014-provider-integration.md)

## Send a token and keep the change

A harness that can make an HTTPS request and securely persist the result
should integrate directly with Clear402. Its trusted payment code can use
the HTTP API or the optional Python Agent SDK. Both paths use the same
payment contract. Neither requires a customer API key, a provider-managed
working balance or a Model Context Protocol (MCP) server.

    Harness  ── question + 10-credit token ──▶  Clear402
    Harness  ◀── answer + 9-credit token ────  Clear402

At one credit per answer on a fee-free route, the returned token funds
the next purchase. The original token has been consumed. Keep payment
material in trusted application code, outside the model’s context.

### Direct integration choices

- **HTTP** — Verify the [offer](../website/api-reference/models.md#verify-an-offer)
  and unpaid challenge. For a larger token, require an offer with change
  and check its tender limit. Send the approved request to
  `POST /v1/chat/completions` with the selected route, `X-Cashu`,
  `X-Clear402-Change` and `Idempotency-Key`. Follow the
  [request and response example](../website/api-reference/overview.md#pay-with-x-cashu-and-get-change).
  Save the validated `payment.change_token` as the next spendable token.
  With exact payment there is no change to spend.
- **Python** — Use the [Agent SDK](../sdk/README.md) to manage the same
  exchange and encrypted payment journal. Persist a unique `purchase_id`
  for each intended step before calling the client. Resume that ID for
  an interrupted step and use a fresh ID for a new purchase.

The harness owns assignment approval, budgets and work progress in both
cases. A user may still sign in to the harness. Clear402 can keep its own
upstream provider credentials private.

## Discover requirements in Taskwell

[Taskwell](https://github.com/trbouma/taskwell) is the reference implementation
for funded agent harnesses. Run real assignments in Taskwell to discover
what a harness needs. Validate each reusable requirement through the
Clear402 HTTP API or Agent SDK independently of Taskwell. Then ask whether
a second harness can use it without adopting Taskwell’s workflow.

### A recovery requirement from two live assignments

In [Taskwell 002](https://github.com/trbouma/taskwell/blob/main/website/milestone-002.md),
ten Clear Brazil Inference Credits funded a weekend plan (four calls)
and a coffee shop proposal (five calls). The final synthesis stalled.
Two credits remained in one token, and the call cost one. Taskwell had
to reserve both credits while keeping the completed drafts available.
After the provider output limit was raised, resuming the saved purchase
produced one answer, one charge and one credit in change.

That experience gives us a repeatable test. Interrupt the last purchase
with two credits remaining. Verify that the token cannot fund a parallel
request, that the harness preserves the drafts and that recovery produces
one usable credit. Also simulate losing the response *after* settlement.
The live incident exercised the unspent case. The second case tests replay
of a completed purchase.

| What Taskwell needs | What to validate in Clear402 or its SDK | What stays in the harness |
| --- | --- | --- |
| Choose work by available credit or preferred model | Discover compatible offers and verify mint, unit, keyset, price and change terms | Rank offers and obtain user approval |
| Keep spending within an assignment allowance | Expose the actual per-call charge, tender and change | Reserve funds, count approved charges and stop at the ceiling |
| Use change on the next assignment | Return verifiable change that can fund another request | Maintain balances across jobs and separate users |
| Finish interrupted work | Recover the same purchase without a second charge | Match the purchase to the right step and resume the workflow |

## How a requirement becomes reusable

1. Reproduce the need in a Taskwell assignment and record the expected
   work result, charge and remaining balance.
2. Reduce it to a standalone request and recovery test. Keep Taskwell
   sessions, LangGraph state and assignment IDs out of the public contract.
3. Test the smallest API or SDK change against that case and existing
   text clients. Repeat the assignment in Taskwell and reconcile the result.
4. Validate portability with an independent client. Record which cases
   actually passed before claiming support for another harness.

The next candidates are **system instructions** and **structured tool
calling**. Start with a Taskwell review that needs a consistent editorial
instruction, then one that needs a tool result such as a venue capacity.
Verify message order, tool call IDs, the price of each turn and recovery
without executing the tool twice. These are proposed experiments.
Taskwell retains authority over tool permissions and execution.

## Direct integration test — buy three reviews

Start with a simulated ten-credit token. Authorize up to three credits
for reviewing a community barbecue plan. For each approved check, the
harness sends a short summary directly to Clear402 and saves the returned
change before starting the next check. It assembles the results locally.

| Successful review | Token presented | Charged | Replacement token | Remaining authorization |
| --- | ---: | ---: | ---: | ---: |
| Supplies | 10 | 1 | 9 | 2 |
| Schedule | 9 | 1 | 8 | 1 |
| Open questions | 8 | 1 | 7 | 0 |

The example assumes a fee-free Clear route with change. A fourth purchase
must stop even though seven credits remain. Any additional paid planning
or synthesis calls would need their own authorization. A review is a paid answer, with no
guarantee that the complete plan is correct.

## Payment and recovery contract

1. **Fund outside the conversation.** The user selects the gateway, route,
   model, mint URL, unit, full keyset, price, maximum tender and assignment
   ceiling. Keep funds, store keys and journals outside the reach of the harness’s
   file and shell tools. Never put bearer tokens in recipes, prompts or logs.
2. **Approve the disclosure.** Show what will leave the machine. Accept only
   the agreed check and bounded plain text. The model cannot choose a payment
   destination, increase the limit or authorize a top-up.
3. **Reserve one step.** Serialize purchases per balance. Bind a stable
   assignment and step ID to a private purchase record before dispatch.
   Check the advertised offer and unpaid HTTP 402 challenge against policy.
   Stop on mismatches or insufficient funds. Never switch to a billed key
   automatically.
4. **Settle before delivery.** Use the [payment with change contract](../website/api-reference/chat-completions.md#payment-with-change).
   Verify the credit identity and that tender equals charge plus change.
   Persist the replacement token and recorded result before releasing the
   review. Expose only the answer and safe accounting details to the harness.
5. **Resume the same purchase.** After a timeout, keep the tender reserved
   and recover using the original endpoint, route, request body, token,
   quote and idempotency key. Reconcile a conflict before continuing.
   A repeated request for a completed step returns its saved result.
   Never credit replayed change twice or repeat downstream actions.

**A charge ceiling and a tender ceiling protect different amounts.**
The first request exposes ten credits to the gateway even though only
three charges are authorized. For a hard limit on funds at risk, provision
a separate three-credit token before starting. Keep unrelated funds outside
that budget.

## Validate direct payment first

- Exercise the contract over HTTP and with the SDK. Confirm the three
  charges above, seven credits left and refusal of a fourth charge.
- Reject a changed price, wrong mint, excessive tender and concurrent
  attempts to spend the same token. Check exhaustion after exact payment.
- Interrupt the client after settlement and again after saving change.
  Resume each case with one charge, one saved result and one usable balance.
  Confirm that prompts, logs and transcripts contain no bearer tokens.

## Optional compatibility through MCP

Consider an adapter only when a harness can invoke external tools but
cannot handle a changing payment token itself. A local Clear402 MCP
server could expose offer discovery, allowance checks, purchase and
recovery as tools. It would use the same SDK and direct payment contract.
The proposal requires no hosted MCP account, additional consumer API key
or central custody of customer balances.

Candidates for a common adapter include [Goose](https://goose-docs.ai/docs/tutorials/custom-extensions/),
[Codex CLI](https://developers.openai.com/codex/mcp/) and
[Claude Code](https://code.claude.com/docs/en/mcp). These integrations
are proposed. Test each with an isolated budget. Protect the payment
store from the harness’s shell and file tools. Bind retries to the
approved purchase even if the MCP request ID changes.

A paid review tool would leave the host’s usual model and billing in
place. Funding that model directly also requires support for the host’s
inference protocol. Clear402 currently supports a
[subset of Chat Completions](../website/api-reference/overview.md).

- **Goose** — Capture the selected [provider’s](https://goose-docs.ai/docs/getting-started/providers/)
  message shapes and test the full tool loop, starting with synthetic data.
- **Codex CLI** — Its [custom provider protocol](https://developers.openai.com/codex/config-reference/)
  requires the Responses API. Clear402’s Chat Completions subset cannot
  serve as that endpoint today.
- **Claude Code** — Evaluate a [supported Claude gateway](https://code.claude.com/docs/en/llm-gateway)
  and provider terms. Anthropic does not support routing Claude Code to
  non-Claude models through a gateway.

Before offering any primary model route, test system instructions,
tool definitions, call IDs, tool results, streaming and interruption.
Specify when a tool-requesting turn incurs a charge. Reject unsupported
requests before payment and leave tool execution with the harness.
