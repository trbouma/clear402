# 015 — Enabling Funded Agents in Third-Party Harnesses

**Reference implementation · Taskwell**

**Proposed MCP clients · Goose, Codex CLI and Claude Code**

[Visitor overview](../website/milestone-015.md) · [Agent SDK](../sdk/README.md) · [Architectural boundary](009-funded-agent-harness-integration-and-autonomous-task-execution.md) · [Provider offer](014-provider-integration.md)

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

## One Clear402 MCP server for three harnesses

The Model Context Protocol (MCP) lets a harness discover tools and call
them through a standard interface. Build one local server using the
[Python Agent SDK](../sdk/README.md). Each harness would register the
same program using its own configuration and launch it over standard
input and output (stdio). Test each client separately.

| Client | Proposed test using the same paid review tool |
| --- | --- |
| [Goose extension](https://goose-docs.ai/docs/tutorials/custom-extensions/) | Add a review to a reusable [event planning recipe](https://goose-docs.ai/docs/guides/recipes/). |
| [Codex CLI](https://developers.openai.com/codex/mcp/) | Ask for a second opinion on a short, approved release checklist. |
| [Claude Code](https://code.claude.com/docs/en/mcp) | Check a deployment plan for missing rollback steps before editing it. |

The harness keeps its normal model, tools, permissions and billing.
That model calls the MCP tool. The server converts the approved input
to a plain-text request that Clear402 can already process. This path
does not require the paid model to understand MCP or issue tool calls.

    Goose / Codex CLI / Claude Code
                  │  MCP tool call
                  ▼
          Clear402 MCP server ── allowance and step records
                  │
          Python Agent SDK ───── encrypted payment store
                  │  HTTPS
                  ▼
               Clear402 ──────── inference provider

### Proposed tool contract

| Tool | Behavior | Charge |
| --- | --- | --- |
| `get_balance` | Show the allowance remaining for this assignment and any reserved amount. | None |
| `list_offers` | Show approved models, accepted credits, prices and change terms. | None |
| `purchase_inference` | Submit an approved summary for a specific review step. Return text, charge and remaining allowance, or a pending status. | One approved purchase per step |
| `get_purchase` | Look up the saved step and recover the same purchase if necessary. | No additional purchase |

These names describe a proposal. Start with text reviews. Consider
[decisions](../website/api-reference/decisions.md) and
[briefings](../website/api-reference/briefings.md) only after validating
their payment and recovery behavior separately.

Bind the user, assignment and allowed steps outside model control.
A host may restart a tool call with a new MCP request ID. Use the durable
approved step to identify the purchase across restarts. Never use the MCP
request ID as the payment retry key. A revised summary needs fresh approval.

A common implementation does not imply a shared wallet. Start with one
isolated budget per pilot. If multiple clients later share funds, enforce
a single reservation across processes. A local process alone cannot hide
tokens from a harness with unrestricted shell access. Run the payment
component under an isolated security context and restrict access to its
store, keys and configuration.

## First experiment — buy a second opinion

Run the same community barbecue review in each harness with a fresh
simulated budget. The user approves a short summary and three review steps.
The MCP server checks each step against a three-credit allowance backed
by a ten-credit token. It can reject a fourth call even if the model asks
for one. The harness assembles the reviews into a final report.

The SDK handles the paid exchange. Clear402 quotes and settles one request
at a time. The mint checks the proofs. No assignment state belongs at the mint.

| Successful review | Token presented | Charged | Replacement token | Remaining authorization |
| --- | ---: | ---: | ---: | ---: |
| Supplies | 10 | 1 | 9 | 2 |
| Schedule | 9 | 1 | 8 | 1 |
| Open questions | 8 | 1 | 7 | 0 |

The example assumes a fee-free Clear route with change. A fourth purchase
must stop even though seven credits remain. The base model’s planning
and synthesis costs are separate. A review is a paid answer, with no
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
   A repeated tool call for a completed step returns its saved result.
   Never credit replayed change twice or repeat downstream actions.

**A charge ceiling and a tender ceiling protect different amounts.**
The first request exposes ten credits to the gateway even though only
three charges are authorized. For a hard limit on funds at risk, provision
a separate three-credit token before starting. Keep unrelated funds outside
that budget.

## Funding the primary model is a separate integration

MCP covers the extra service. Funding the reasoning that drives each
harness would require a payment-aware provider adapter. The [current
API](../website/api-reference/overview.md) handles non-streaming text
completions. A static API key field cannot manage rotating change tokens.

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

## Pilot acceptance criteria

- In each client, discover the same tools and verify that balance and
  offer queries make no paid requests. Retry a step with a fresh MCP
  request ID and check that no new payment is created.

- Run the three checks with simulated funds first. Show three charges,
  seven credits left and a fourth call refused. Test early completion too.
- Reject a changed price, wrong mint, unsupported input and concurrent
  attempts to spend the same token before sending funds.
- Interrupt a purchase after settlement and again after saving change.
  Resume each case with one charge, one saved result and one usable balance.
- Inspect transcripts and tool output for secrets. Verify that declining
  the paid tool leaves each harness’s usual operation intact.
- Only after a controlled live test, record the client and server versions, offer,
  accounting and recovery outcomes. Report a paid tool and a funded
  primary model as separate milestones.
