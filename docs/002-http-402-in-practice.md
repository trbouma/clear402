# 002 · HTTP 402 in practice

**Live proof of concept · Clear402 [ca1792b](https://github.com/trbouma/clear402/commit/ca1792b)**

[Visitor brief](../website/milestone-002.md) · [Milestone 001](001-three-ways-to-pay.md) · [Rate sheet configuration](../website/routes.md) · [HTTP API](../website/api.md)

## What this establishes

A service operator can quote a request, accept community credits or
Bitcoin over Lightning and deliver a response from a local or commercial
model. Credit issuance, service pricing and the buyer's choice are
independent. A buyer needs no individual commercial model subscription.
The gateway operator remains responsible for upstream charges.

The gateway uses HTTP 402 as the unpaid response. Its Clear challenge
travels in `X-Cashu`. Model and Lightning terms come from `/api/terms`.
A direct client resubmits the selected route and question with an
exact-price token and idempotency key. OakGate and Lightning use separate
QR orders. Only a user selecting Lightning causes invoice creation.
The gateway's token, order and retry conventions are application-specific.

## Evidence

| Check | Result |
| --- | --- |
| Conversation and prepayment | [Session memory](https://github.com/trbouma/clear402/commit/b0bf374) and [prepaid requests](https://github.com/trbouma/clear402/commit/e0e2e4f) support follow-ups, refills and returning to single payments. |
| Hosted inference | After [OpenRouter integration](https://github.com/trbouma/clear402/commit/1ab6c0b), a completed five-request Clear Credits purchase matched five saved answers for GPT-4.1 Nano. The provider key showed activity. Provider billing was checked only in aggregate. |
| Shared currency | The live rate sheet offered Gemma 3 and GPT-4.1 Nano for one ImagineIF credit or 21 sats each. Gemini 2.5 Flash-Lite was added at two credits or 42 sats to demonstrate differential pricing. Public terms and unpaid challenges matched. No paid Gemini inference was verified in that check. |
| Compatibility | 106 tests passed at the routing milestone. Mobile-width browser checks covered selection and payment review. An existing 105-sat invoice retained its waiting state across deployment. |
| Configuration | The live sheet evolved after the code release. The [example file](../rates.example.yaml) is a starting configuration. Consult [active rates](https://compute.safebox.dev/rates) for current offers. |

## Limits and next experiment

The pilot uses one gateway process. Direct-token early replies expose
the operator to settlement risk. QR orders require receipt confirmation
before inference. A browser pass depends on tab storage and the original
route terms. Reconcile outstanding purchases before repricing. Model
changes start a fresh conversation. Hosted processing shares submitted
context with external providers.

For the next feasibility test, give a software buyer an explicit budget,
allowlisted service and mint, and per-request ceiling. Demonstrate one
approved purchase, one rejected quote and a retry after an interrupted
response. Verify one debit and one saved answer for the approved purchase
and no debit for the rejection. Autonomous budget enforcement and other
metered services remain proposals.
