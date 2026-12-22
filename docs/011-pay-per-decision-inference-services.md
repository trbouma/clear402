# 011 · Pay-Per-Decision Inference Services

**Design and local pilot · 22 December 2026 · Disabled by default**

The [implemented pilot](../website/api-reference/decisions.md) uses the
existing Ollama adapter configuration with Gemma 3 1B or 4B. It supports
one uncalibrated yes/no estimate, exact Clear settlement and optional Clear
change. The Python SDK exposes `FundedClient.decide()`. Use the pilot guide
for current routes and configuration. The broader interface below is a design.

Six local SDK-to-gateway calls used real Gemma inference and simulated mint
settlement. [See the comparison](../website/milestone-011.md#what-happened-in-testing).
Disposable tests covered malformed responses, a restart during settlement,
a lost reply with change and conflicts with chat payments. A live OakGate
decision purchase and return of change remain unverified.

[Visitor overview](../website/milestone-011.md) · [Current API](../website/api-reference/overview.md) · [Python Agent SDK](../sdk/README.md)

A funded application could buy a structured assessment of a situation.
For example, a community network could ask whether an incident report
needs immediate human review. The service would return a value the
application can use directly, together with a payment receipt and any change.

[009](009-funded-agent-harness-integration-and-autonomous-task-execution.md)
puts the application in charge of tasks, tools and actions.
[010](010-oakgate-clear402-funded-agent-round-trip.md) verified a two-credit
purchase and return of change for a **chat** answer. This proposal applies
that payment pattern to a different inference contract. It records no new
live transaction or provider integration.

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

The initial pilot should support text or JSON state and one `noul` question.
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

A native decision backend is the preferred reference. A chat model constrained
to return JSON could test the interface locally. Label that mode explicitly.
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

## Pilot acceptance criteria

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
