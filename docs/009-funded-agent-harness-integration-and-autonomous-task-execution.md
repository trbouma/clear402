# 009 · Funded Agent Harness Integration and Autonomous Task Execution

**Design proposal · 21 December 2026 · First reference implementation planned in Python with LangGraph**

[Visitor overview](../website/milestone-009.md) · [Python Agent SDK](../sdk/README.md) · [Payment API](../website/api.md#cashu-sats-with-change)

Can a sponsor give an agent a task and a fixed budget, then receive a
useful artifact and an account of what it cost? The first demonstration
will produce a short, sourced Markdown briefing on Mainstay development.

[007](007-clear402-agent-sdk-and-agent-harness-integration.md) verified
the SDK with Clear Brazil Inference Credits.
[008](008-walletless-bitcoin-payments-for-ai-agents.md) verified three
paid answers with one 77-sat Cashu token. In both tests the caller chose
the questions in advance. Here the agent will decide which evidence to
investigate, within a set of actions the sponsor permits. The workflow
and budget below are proposed acceptance criteria.

## Reference assignment

> Review the last seven days of public development activity in Clear,
> Safebox-Acorn and OakGate. Identify the most significant change, explain
> its implications for the ecosystem and flag one question worth following
> up. Cite the evidence. Spend at most 100 sats.

Pin the date range, repository names and default-branch revisions when
the run starts. Fetch public commit metadata with a read-only tool.
Store a bounded snapshot with short source IDs, titles, dates, full commit
IDs and permanent links. Distinguish a successful empty query from a
failed or truncated one. If a repository is unavailable, state the gap
in the briefing. If no evidence is available, stop before buying inference.

The deliverable is `briefing.md` in a dedicated run directory. Include
the reporting window, a finding or coverage note for each project,
one cross-project implication, an open question and linked sources.
Write a separate `costs.json` with the unit, initial funding, unique
completed purchases, charges, mint fees and remaining face value.

## Architecture and boundaries

Use a standalone example under `examples/funded-agent/` with its own
optional LangGraph dependencies. Keep the gateway and SDK installable
without the harness. The first version needs no proxy or new server API.

| Component | Responsibility |
| --- | --- |
| Sponsor | Select the task, repositories, model, route, trusted mint and keyset. Fund one encrypted SDK budget and decide on refills. |
| LangGraph harness | Persist task state, choose the next permitted step, enforce limits and resume paused work. |
| Local tools | Fetch approved public records, validate source IDs, render links and write the report inside the run directory. |
| Clear402 Python SDK | Verify the offer, serialize purchases, protect bearer tokens, recover pending payments and retain change. |
| Clear402 gateway and receiving Acorn | Run the selected model, settle the service price and return any change. |
| Mint | Check proofs, apply the input fee and issue replacement proofs. |

Use a [LangGraph state graph](https://docs.langchain.com/oss/python/langgraph/overview)
with a durable local checkpointer and a stable thread ID per assignment.
Keep the SDK store and its key outside graph state. Pass only a narrow
purchase function into the graph. Keep funding, release and access to
the wallet exclusively in the sponsor process.

## How the agent chooses its next step

1. **Collect.** Build the source snapshot locally. Give the model a compact
   list of candidate changes from all three repositories.
2. **Plan.** Ask the model to select source IDs and one question to explore.
   Validate the selections against the snapshot. The harness resolves the
   IDs to approved sources and fetches bounded excerpts.
3. **Assess.** Ask which change matters most and why. Let the model request
   one additional source from the list or proceed directly to drafting.
4. **Check an implication if needed.** Fetch that source locally and buy
   one focused comparison only if enough budget remains for the final draft.
5. **Draft and save.** Ask for concise findings tagged with source IDs.
   Check references, insert the trusted links, render the report and write
   both files atomically using temporary files and replacement. If the
   report lacks support, mark it incomplete and preserve the evidence.

Use conditional edges for the optional investigation and the funding
pause. Set a maximum of four paid decisions and one follow-up lookup
for the initial assignment. A short path can finish in three purchases.
A refill alone must never expand the allowed tools or decision limit.

The current SDK accepts non-streaming text with alternating user and
assistant messages. Each user message is limited to 500 characters.
Build a compact prompt per step, using short source IDs and bounded
excerpts. Enforce the [gateway’s history limits](../website/api.md)
as well. Keep full records locally. Parse a small set of text choices
such as `CHECK S3` or `DRAFT`. Reject invalid choices without running tools
or silently buying a correction. Native function calling is unnecessary.

Treat repository text and model output as untrusted data. Neither can
select a new URL, command, file path, payment route or spending policy.
Do not give the model shell access, wallet access or a general-purpose
network tool. Never send credentials, payment tokens or checkout secrets
to the model, graph checkpoints, tracing services or report.

## Purchase and restart contract

A graph step may run more than once. LangGraph documents that a node with
an [interrupt](https://docs.langchain.com/oss/python/langgraph/interrupts)
starts again from the beginning when resumed. Separate request preparation,
paid execution and the funding pause into distinct nodes.

Before calling the SDK, checkpoint the exact model, messages, budget reference
and a unique stable purchase ID such as `run-7f2a.assess.1`. Snapshot the
inputs so a new commit cannot change a retried request. On restart, reopen
the same encrypted budget and thread. Never derive a fresh ID just because
the process restarted.

| Outcome | Harness action |
| --- | --- |
| Completed | Save the result and update costs once per purchase ID. A replay with the original body returns the cached answer. |
| `PaymentPending` | Pause other spending and call `client.resume(purchase_id)` with bounded backoff. Preserve the pending record if it remains unresolved. |
| `FundingRequired` | Checkpoint the unfinished task and ask the sponsor to stop or fund it. After funding, retry the same unpurchased step. |
| `ReviewRequired`, policy mismatch or unreadable store | Stop for reconciliation. Preserve both stores and do not substitute a new budget or provider. |

A pending purchase locks the tender. Never interpret zero available funds
as exhaustion until pending status is clear. If an idle remainder is too
small, the sponsor can privately release it using a stable release ID
before loading a replacement token. Version 0.2 does not merge tokens.
Record releases and additional funding separately. A resume signal must
never contain spendable funds.

## Illustrative budget

Assume the [Cashu sat offer](../website/api.md#cashu-sats-with-change)
costs 21 sats per answer and each swap costs one sat. The SDK checks the
actual fee against its cap before each payment. Local tools incur no
Clear402 inference charge.

| Paid decision | Service | Mint fee | Sats left |
| --- | ---: | ---: | ---: |
| Initial funding | — | — | 100 |
| Select evidence | 21 | 1 | 78 |
| Assess significance | 21 | 1 | 56 |
| Check an implication, if needed | 21 | 1 | 34 |
| Draft the briefing | 21 | 1 | 12 |

The longer path spends 88 sats. Skipping the comparison leaves 34 sats.
The initial token bounds total exposure. The gateway sees the tender and
the returned change, so direct reuse requires trust in the service.
For a Clear credit demonstration, provision a separate approved budget
and use that route’s own pricing and change policy.

## Acceptance tests

- Run against fixed public-data fixtures first. Demonstrate both paths,
  a missing repository, an invalid source ID and an attempted instruction
  embedded in a commit title. Check that only approved tools run.
- Verify that each link resolves to a captured source. Have a reviewer
  check whether the cited material supports the claims. A valid ID alone
  cannot establish factual accuracy.
- Interrupt after settlement but before saving the graph result. Restart
  with the same ID and verify one charge, one cost entry and one report.
- Start with insufficient funds. Show the pause, sponsor refusal and a
  separate approved refill run. Confirm no new purchase during the pause.
- Reconcile the budget with gateway receipts and the remaining token.
  For the four-purchase example, expect 84 sats in service charges, four
  sats in fees and 12 sats unspent. Check that the report, cost summary
  and graph state contain no payment secrets.
- Only after the offline checks, run the bounded assignment against live
  public repositories with an explicitly funded budget. Record observed
  results separately from these projections.
