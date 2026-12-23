# 013 — Intelligence Credits and Pay-Per-Use Intelligence Services

**Design proposal · 22 December 2026**

[Visitor overview](../website/milestone-013.md) · [012 — World Brief](012-pay-per-briefing-intelligence-services.md) · [004 — Funded agents](004-funded-agents.md) · [009 — Architectural boundary](009-funded-agent-harness-integration-and-autonomous-task-execution.md)

## What is the buyer paying for?

Before a minister walks into a meeting, a staff member may have five minutes
to answer a specific question. Has the ferry crossing reopened, or have
the two governments only agreed to resume talks?

A model can summarize the material the staff member supplies. A briefing
provider can also monitor the relevant ports, compare official notices with
local reporting, check dates and identify what remains unresolved. The
buyer can specify a deliverable and know its price before any of that work
begins. The provider bears the cost of the searches, model calls and review
it chooses to perform.

**Intelligence Credits** would give a person, device or agent a prepaid
budget for those deliverables. A treasury could issue a distinct Clear
Mint Unit (CMU) and agree with independent providers on acceptance and
redemption. One credit is a pricing unit. The quantity required depends
on the service.

## Starting point

The [live World Brief pilot](https://compute.safebox.dev/briefings) charges
one **Inference Credit** from Clear Brazil. Clear402 selects recent RSS
reports, calls Mistral Small through OpenRouter and checks the format and
citation IDs. The compact result separates developments from their impact.
These checks cannot establish the truth of a report.

SmartThing's [CrowPanel implementation](https://github.com/trbouma/smartthing/blob/main/website/daily-brief.md)
supports scheduled and on-demand purchases. Physical testing is pending.
It pins the current Inference Credit asset and one-credit offer.

**013 proposes a new treasury program and a service catalogue.** It does
not issue credits, rename existing balances, change the live price or
authorize any device to spend a new asset.

## An illustrative rate sheet

| Service | What the provider commits to deliver | Intelligence Credits |
| --- | --- | ---: |
| World Brief | Up to three ranked developments from the past 24 hours, with a cutoff and implications | 1 |
| Regional briefing | Changes in a specified region since the previous edition, including local reporting | 2 |
| Economic and monetary briefing | Policy announcements, effective dates and the next scheduled decisions | 3 |
| Multi-source assessment | Comparison of independent accounts, points of agreement and unresolved contradictions | 5 |
| Strategic risk assessment | Scenarios for a stated horizon, assumptions and indicators to monitor | 10 |
| Customized executive briefing | A brief for an agreed question, audience and deadline, with the specified level of review | 20 |

These prices are examples. A treasury need not promise a fixed exchange
rate between an Intelligence Credit, an Inference Credit and a satoshi.
Two providers may price the same service differently. A provider can
also accept an existing unit if a separate treasury program serves no
purpose.

## A 300-credit allowance

An organization allocates 300 Intelligence Credits to a field office.
A desk display buys one edition at 06:00, noon and 18:00 local time.
Each successful edition costs one credit, even if qualifying reports
are unchanged. With no other spending, the allowance covers 100 days.

On day one the office also requests a five-credit assessment of the
crossing. The day costs eight credits and **292 remain**. A payment
of ten credits for that assessment would return five in change. The
returned five are part of the 292, never additional income.

SmartThing accepts up to 100 Inference Credits per Bluetooth top-up.
The World Brief offer accepts up to 1,000 Inference Credits in a single
payment, including earlier change and reserves. A one-credit briefing
paid with 1,000 credits returns one token worth 999 credits. A future five-credit service would require explicit
client support and authorization. Today the device rejects that price.

## Responsibilities

| Participant | Responsibility |
| --- | --- |
| Issuer and treasurer | Define the program, authorize issuance, agree on redemption terms and reconcile outstanding obligations. |
| Clear mint operator | Operate the mint, enforce issuance authority and prevent double spending. The mint does not classify content or assess editorial quality. |
| Intelligence provider | Publish the price and service description, secure source rights, determine coverage and review standards, and handle corrections and disputes. |
| Clear402 | Advertise the offer, validate the selected payment, deliver the result and support recovery of the purchase and change. |
| Safebox-Acorn and OakGate | Hold and transfer supported credits, fund devices and receive change or provider proceeds. |
| SmartThing or an agent harness | Choose an approved service, enforce its budget and schedule, preserve pending payments and present the result. |

Acceptance gives the credit its practical use. A label alone cannot
restrict what a bearer buys. A treasury seeking a restricted program
must define the participating providers and eligible redemption claims.
A provider that accepts the unit can spend it elsewhere by agreement or
[redeem under the treasury's terms](004-funded-agents.md#how-a-provider-could-receive-fiat).
Fiat payout requires a separate agreement, funding and reconciliation.

## What a service offer must settle before purchase

1. **Product.** Identify the provider, service version, geographic scope,
   reporting window, freshness threshold, source policy, output size,
   delivery deadline and whether a human reviews the result. Distinguish
   reported facts, analysis and uncertainty.
2. **Payment.** Quote the price, mint URL, unit, full keyset, maximum
   tender, change terms and expiry. Match the complete asset identity.
   Never select a balance by its friendly name or silently substitute
   another credit, Lightning or a more expensive model.
3. **Delivery.** Bind the purchase to the reviewed question or edition
   and cutoff. Specify what happens if sources are stale, accounts
   disagree or no answer meets the evidence threshold. Disclose any
   external processing of confidential questions before submission.
4. **Recovery.** Preserve the request, tender, quote and private retry
   key. Recover the same result and change after a lost reply. Pause
   further spending while settlement is uncertain. A correction should
   identify the superseded edition and must not trigger a new charge.

The [current token checkout](../website/api-reference/briefings.md)
validates the generated result before settlement. OakGate QR collects
payment first. A failed QR delivery can require operator review and has
no automatic refund. Providers must disclose their delivery and remedy
terms. A payment receipt proves payment, not the accuracy of an assessment.

## First proposed pilot

Keep the current World Brief route and wallet bindings intact. Start with
one treasury, one provider and a separate five-credit multi-source offer.
Give the provider two reports announcing talks and a port notice showing
that sailings remain suspended. Check that it distinguishes a negotiation
from a reopening and flags conflicting evidence.

Rehearse an exact payment, ten credits tendered with five returned, and
recovery after losing the reply. Verify that existing Inference Credits
cannot be substituted, that an unfunded client stops, and that a second
provider can accept the returned change only after agreeing to the same
unit. Record source coverage, delivery time, corrections, actual provider
cost and treasury reconciliation before setting a public rate.
