# 011 · Pay-Per-Decision Inference Services

**Live pilot verified · 22 December 2026 · Disabled by default**

An agent paid one Inference Credit for a structured assessment from
DeepSeek V4.1 Flash through Numes. The original OakGate wallet accepted
the other credit back as change. This extends the [chat purchase in
010](010-oakgate-clear402-funded-agent-round-trip.md) to a yes/no question.
As in [009](009-funded-agent-harness-integration-and-autonomous-task-execution.md),
the application decides what action to take.

[Visitor overview](../website/milestone-011.md) · [Decision API](../website/api-reference/decisions.md) · [Python Agent SDK](../sdk/README.md#buy-a-decision)

## Live round trip

The test used real Inference Credits from [Clear Brazil](https://brazil-mint.safebox.dev/v1/info)
and a synthetic incident. No engineer was paged.

> All network services are offline. Urgent help needed.

**Question:** Does this incident require immediate review by the duty engineer?

| Stage | Verified result |
| --- | --- |
| Issue | OakGate issued a two-credit Cashu token with zero sender fee. |
| Check the offer | The Python SDK verified the unpaid HTTP 402 challenge, model, mint, unit, full keyset, one-credit price and change terms. |
| Request | `FundedClient.decide()` called `POST https://compute.safebox.dev/v1/decisions?route=decision-deepseek` with one `noul` question named `urgent`. |
| Infer | Numes served `numes://deepseek/deepseek-v4.1-flash:free`. The settled result was `answers.urgent.noul = 0.95` with `calibrated = false`. |
| Settle | Clear402 collected one credit and returned a fresh one-credit token. |
| Redeem | OakGate completed one scan of that change token in the issuing wallet, for the same mint and unit. |

The asset was `cmu-008057f10479383f` at `https://brazil-mint.safebox.dev`.
The gateway used the payment terms of `inference-mistral` while selecting
DeepSeek for decisions. The upstream free tier and the gateway's price are
independent. The agent needed no Numes account or provider key. Clear402
used its own credentials and sent only the inference input to Numes.

### Recovery and reconciliation

Numes reported exhausted capacity (HTTP 429). Clear402 returned HTTP 502
and the SDK kept the purchase pending. The first receipt check found no
purchase for the submitted token. The client resumed the saved purchase
with the same input, payment and idempotency key until it received HTTP 200.

Read-only checks on Beelink matched the issued token to exactly one
settlement, the saved estimate to the SDK result and the returned token
to one completed OakGate redemption. No answer remained pending for this
purchase. The wallet spent **2 − 1 = 1 Inference Credit**. This verifies
one settlement across retries. It does not establish how many times the
provider attempted inference.

## Pilot scope and earlier tests

The pilot accepts text or JSON state and one yes/no question. It supports
local Gemma 3 1B or 4B through Ollama and the hosted DeepSeek route above.
Both use structured model output. The 0.95 score expresses the model's
judgment that immediate review was warranted. It is uncalibrated.

[Six earlier Gemma calls](../website/milestone-011.md#local-comparison)
used real inference with simulated settlement. Isolated tests also covered
malformed outputs, settlement restarts, lost replies with change and chat
payment conflicts. All 215 tests passed for the hosted pilot at
[`f934dd0`](https://github.com/trbouma/clear402/commit/f934dd0d7b14f52c05f851d6064640788a4c93f1).
The five chat models and ten offers were unchanged after deployment.

## Broader design

The following sections describe the design and possible extensions.
See the [pilot reference](../website/api-reference/decisions.md) for the
implemented contract. Multiple questions, choices and scores remain proposals.

## What counts as one purchase?

Start with **one bounded request, one price and one complete set of answers**.
An offer would publish the model, operation, accepted question types, input
limits, maximum question count, asset, price and any change terms. A client
could compare offers before presenting funds. A request outside those limits
would fail validation before payment or inference. No partial billing or
per-question surcharge is implied.

The [TensorX decision API](https://docs.tensorx.ai/api-reference/decision-models)
provides a reference for the question vocabulary and response shape. The
Clear402 contract below is illustrative. An operator would have to enable
and test a backend before advertising its capabilities.

| Question | Example | What the caller receives |
| --- | --- | --- |
| `noul` | Does the report warrant immediate review? | Probability that the proposition is true |
| `choice` | Which team should review it? | Selection among named options and their probabilities |
| `score` | How severe is the incident on a defined scale? | Assessment against ordered levels and their distribution |

The pilot supports text or JSON state and one `noul` question.
Add multiple questions, choices and rubrics only after their validation and
pricing rules have been tested. A score’s confidence and the probability of
a particular outcome are different quantities.

## Proposed interface

Extend model discovery and route terms with an explicit decision capability.
Keep existing chat offers and their defaults intact. A decision-only model
should appear only to clients requesting that capability. Route selection
must reject a chat offer on the decision endpoint and vice versa.

The following example uses a fictional route and model. It illustrates the
unpaid request. All amounts, identifiers and model outputs below are examples.

```http
POST /v1/decisions?route=incident-review HTTP/1.1
Host: compute.safebox.dev
Content-Type: application/json

{
  "model": "example/incident-triage",
  "state": {
    "report": "The backup link is down. The clinic is still online, but its main connection has dropped twice this morning."
  },
  "questions": {
    "urgent": {
      "type": "noul",
      "instructions": "Does this report warrant immediate review by the duty engineer?"
    }
  }
}
```

A valid unpaid request would return HTTP 402 with a `creqA` challenge in
`X-Cashu`. The client would compare the challenge and offer against its
approved model, gateway, mint, unit, full keyset, price and budget.
For a two-credit tender on a one-credit offer, it would repeat the same
request with these additional headers.

```http
X-Cashu: <two-credit-cashuB-token>
X-Clear402-Change: <current-offer-quote>
Idempotency-Key: <private-64-character-lowercase-hex-key>
```

An illustrative settled HTTP 200 response follows. The keyset and token are
placeholders. Usage would come from the provider when available.

```json
{
  "model": "example/incident-triage",
  "answers": {
    "urgent": {"type": "noul", "noul": 0.94}
  },
  "usage": {"input_tokens": 96, "output_tokens": 0, "total_tokens": 96},
  "settlement": "settled",
  "payment": {
    "mint": "https://brazil-mint.safebox.dev",
    "unit": "cmu-008057f10479383f",
    "keyset": "<full-approved-keyset-id>",
    "received": 2,
    "charged": 1,
    "change": 1,
    "change_token": "<one-credit-cashuB-token>"
  }
}
```

The application could alert the duty engineer when the estimate exceeds
0.90. The operator sets that threshold and decides how to handle uncertainty,
outages and missed alerts. Clear402 would have no credentials to page the
engineer, modify the network or authorize a repair.

## Changes inside Clear402

| Component | Proposed change |
| --- | --- |
| Discovery and rate sheet | Describe supported operations per offer. Bind the operation and limits to the change quote. |
| Request adapter | Validate the model, state, question IDs, types, instructions and criteria. Reject unknown fields, duplicate IDs, unsupported modalities and oversized requests. |
| Inference | Separate the existing text-only chat call from decision execution. Pass only the validated inference input to the selected backend. |
| Result validation | Require exactly the requested answer IDs and types. Check finite probabilities in range, distributions summing to one within tolerance, valid choices and rubric bounds. Reject malformed or partial results before accepting payment. |
| Settlement and recovery | Reuse payment checks, proof reservations, split journals and replay protection. Store a versioned structured result and usage so a retry can return the same decision and change. Preserve existing chat receipts. |
| Python SDK | Add an optional decision call with typed results. Keep payment material inside the trusted client and expose only the assessment to the calling workflow. |

A native decision backend is the preferred reference. The pilot constrains chat models
to return JSON and advertises the structured backend in each offer.
Validate predictions against representative, labelled outcomes before relying
on numerical thresholds. Correct JSON alone establishes no calibration.

## Payment and failure rules

- Begin with exact Clear payments and optional Clear change. For future
  Cashu sat offers, require positive change and enforce both fee caps using
  the [existing sat rules](../website/api.md#cashu-sats-with-change).
  The browser chat, QR, Lightning and prepaid paths retain their current behavior.
- Bind retries to the endpoint, offer, model, canonical state, complete
  question schema, payment and private retry key. Preserve rubric order.
  Changed inputs under an existing purchase must conflict, including a
  changed instruction with an otherwise identical question ID.
- Require settlement before releasing a decision in the pilot. Persist the
  validated result before settlement. Resume a pending settlement without
  running the model again. An uncertain provider or mint outcome requires
  reconciliation before a new purchase.
- Keep bearer tokens, returned change and retry keys out of model inputs,
  logs and examples. Minimize submitted state and disclose the provider’s
  data handling. A gateway account is unnecessary for the proposed buyer
  flow. Operators may still need upstream accounts and credentials.

## Pilot regression checklist

1. Verify an unpaid quote without dispatching inference. Reject unsupported
   inputs, wrong assets and over-budget tenders without collecting funds.
2. Exercise a valid answer, a missing answer and an out-of-range probability.
   Confirm that only the valid result can reach settlement.
3. Repeat the two-credit OakGate exercise from 010. Match one settled
   decision, one credit collected and one credit redeemed by the sponsor.
4. Interrupt delivery after settlement. Recover the same answer and change
   with no second charge. Check conflicts across endpoints and question sets.
5. Run the existing chat, payment, SDK and recovery suites with decision
   support both disabled and enabled. Keep the pilot opt-in until these pass.
