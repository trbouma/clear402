# 022 — Funded Subagents and the Distribution of Purchasing Power

**Architecture brief · Proposed multi-agent workflow informed by live Goose trials**

[Visitor overview](../website/milestone-022.md) · [004 · Funded agents](004-funded-agents.md) · [016 · Funding Gateway](016-clear402-funding-gateway.md) · [020 · Harness economics](020-economic-awareness-in-funded-agent-harnesses.md) · [021 · Provider pilot](021-clear402-as-a-reference-implementation-for-inference-providers.md)

**Fund the task. Don’t delegate the account.**

A parent agent can divide an assignment among several workers. Could it
divide the purchasing power just as easily? This brief proposes giving
each subagent a distinct prepaid allowance. The parent chooses how much
to hand over. The worker can buy inference from a compatible provider,
return its work and send back the unspent value.

## Evidence from one agent

Goose built an Inference Cost Calculator using Qwen3 Coder through
OpenRouter in Clear402 pass-through mode. The operator kept the OpenRouter
key. Goose presented a Clear Brazil Inference Credit token, saved the
change and reused it on each subsequent call.

| Starting allowance | Input tokens | Output tokens | Charge across six calls | Final balance |
| ---: | ---: | ---: | ---: | ---: |
| 38,656 | 33,037 | 4,351 | 37,388 | 1,268 |

At one credit per input or output token, the six receipts reconciled
with Goose’s local journal. The user saw the balance update automatically.
The first response cost 5,636 credits. The next five cost 31,752 combined.
A parent budgeting for a coding task needs to allow for follow-up work,
including the cost of reading prior context.

This run verified the payment loop in one harness. Distributing allowances
to concurrent workers and collecting their change remain proposed work.

## A parent funds three workers

Suppose a parent has 100,000 Inference Credits to deliver a software
prototype. It gives each worker a separate token. These figures illustrate
a possible allocation and assume no exchange fees or parent inference costs.

| Worker | Deliverable | Allocated | Spent | Returned |
| --- | --- | ---: | ---: | ---: |
| Research | Requirements and sources | 20,000 | 16,000 | 4,000 |
| Coding | Working prototype | 50,000 | 42,000 | 8,000 |
| Testing | Test results and defects | 30,000 | 18,000 | 12,000 |
| **Total** | | **100,000** | **76,000** | **24,000** |

The parent can put the 24,000 returned credits toward another iteration.
It can keep three verified tokens of the same credit type. Combining them
into one token is optional and depends on available consolidation support.

A worker’s allowance covers the whole assignment. A quoted spending ceiling
applies to one call. A 50,000-credit coding allowance can support several
calls capped at 10,000 each. The worker might still run out before it
finishes. It should return a progress report and request a separate top-up
if the parent wants it to continue.

## Where the responsibilities sit

1. **Parent harness.** Discover accepted credits, rates and operation
   limits. Choose a budget and record each assignment, recipient and
   transfer state. Keep spending credentials outside prompts and model
   output. A scheduler can make these decisions without asking a model.
2. **Clear mint through the [Funding Gateway](../website/api-reference/funding.md).**
   Where supported, exchange a token for two independently spendable
   outputs. Verify mint, unit, keyset and amounts. Save both outputs and
   retire the input atomically. Split the remainder again for the next
   worker. Copying a token would give two workers competing claims on the
   same funds.
3. **Worker harness.** Receive one allowance over a protected channel into
   a private journal. Verify the [offer](../website/api-reference/models.md#verify-an-offer),
   reserve the tender and pay through the ordinary Clear402 inference API.
   Save verified change before starting another purchase. The provider
   needs no knowledge of the parent’s task tree.
4. **Return and reconciliation.** Deliver the work and transfer unused
   value separately. Freeze the outgoing token until the parent acknowledges
   receipt. The parent can refresh the returned token to replace any copy
   the worker kept. Count the replacement once, after successful settlement.
   Track each return by assignment and transfer ID so a repeated delivery
   cannot increase the balance twice.

## Failure and trust boundaries

| Event | Required handling |
| --- | --- |
| Split or refresh reply is lost | Keep the input reserved. Replay the identical operation with its saved idempotency key within the recovery window. Preserve unresolved operations for review. |
| Worker loses an inference response | Recover the original purchase or use verified cancellation when eligible. Never reassign a pending payment as available change. |
| Worker stops responding | Preserve its journal for recovery. A bearer transfer gives the parent no automatic recall right. Missing change stays outstanding. |
| Return arrives twice or from the wrong mint | Deduplicate the transfer and check credit identity before counting value. A proof status check alone cannot establish ownership or validity. |

An isolated worker with no other funding source can lose or spend its
entire allowance. A bearer token can be copied or used elsewhere by
anyone who obtains it. It carries no intrinsic task restriction. Keep
parent funds, sibling journals, provider credentials and replenishment
authority out of the worker’s reach. Control tool, file, network and data
access separately. The gateway and mint can see tokens during assisted
exchanges. A provider offering capped pass-through also bears any
upstream cost above the agreed charge.

## A first end-to-end test

The gateway’s default split input limit is 1,000 credits. A larger refresh
or inference tender limit does not raise it. The 100,000-credit example
would require suitably sized independent tokens or explicitly supported
larger splits. Check the deployed funding offer before allocating funds.

Start with ten credits and an eligible fixed-price offer at one credit
per call. Split ten into four and six. Give one worker four credits to
draft a plan and another six to review it. Have each buy one response
and return the remaining three and five credits. Refresh each return
and verify two receipts, eight available credits and no unresolved
reservations. Repeat with a lost acknowledgement and verify the parent
still counts only eight credits. This tests the handoff and recovery
without introducing a new inference endpoint.
