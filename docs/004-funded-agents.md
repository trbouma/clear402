# 004 · Funded Agents and Pay-Per-Use Services

**Design brief · Proposed pilot**

[Visitor overview](../website/milestone-004.md) · [Milestone 003](003-identity-payment-and-compute.md) · [HTTP API and retries](../website/api.md)

**An autonomous system can possess purchasing power without possessing authority over its funder’s account.**

## Fund the agent. Keep the authority.

Suppose a foundation gives a research assistant a budget of 100 credits.
Both arrangements below can enforce that ceiling. The difference is what
the assistant holds when it starts work.

| Question | Delegated spending | Funded spending |
| --- | --- | --- |
| What does the sponsor give the agent? | Permission to charge an account under specified rules. | 100 credits transferred to a separate wallet or delivered as a bearer token. |
| What limits the next purchase? | The account’s authorization rules and remaining spending limit. | The value the agent still holds and the price a provider will accept. |
| How can the sponsor stop spending? | Revoke permission for future charges. | Withhold further funding. Previously transferred bearer tokens generally remain spendable. |
| What happens at the limit? | Further charges require renewed or expanded authorization. | The agent must obtain more value to continue buying. |

## An allowance as a security boundary

If the assistant spends 60 credits and someone steals the remaining 40,
the thief may spend those 40. Possession of the token alone gives them
no way to withdraw the next 100 from the foundation. This boundary holds
only if the agent has no automatic refill, credit line or other route to
the sponsor’s funds.

The allowance limits the sponsor’s exposure to spending. It cannot ensure
that a purchase serves the mission. A sponsor can also restrict providers
or cap each request at two credits. Enforce those rules separately.
An ordinary transferable credit carries no built-in restriction to compute.

## From Funded Agents to Funded Things

A wallet is one way to manage an allowance. In the
[walletless trial](006-walletless-funded-agents.md), an agent bought two
answers with two credits, refreshing the change before its second purchase.
[SmartThing 001 — Funded Things](https://smartthing.safebox.dev/milestone-001/)
shows the same principle on an ESP32. The phone transfers credits over
Bluetooth and can leave. The device buys answers over Wi-Fi and keeps the
change. Even a timer can initiate a purchase without authority to refill
the device from the owner’s wallet.

## Offer one service at a time

A provider defines what a purchase covers, which credits it accepts and
what each unit costs. In Clear402, the unit is a model request. The
provider can run the model locally or arrange hosted inference. The
agent does not need a personal account with the upstream broker.

HTTP 402 signals that payment is required. Clear402 supplies the quote
and payment conventions. Before comparing two offers, the agent needs
to check what each includes. For example, a translation request might
cover one paragraph or a whole report. A payment receipt alone says
nothing about translation quality.

The sponsor can fund the agent once while providers collect payment
one request at a time. Switching providers works only if the next
provider accepts the wallet’s mint and unit. Buying a provider-specific
pack commits that portion of the budget to its route.

## Prepaid Intelligence

**The customer buys a device. The device buys the services it needs.**

A manufacturer could include a finite allowance of inference credits in
the price of a pocket translator. The customer prepays once at the shop.
A provider earns credits as it delivers each translation. Clear402 quotes
the price per request, and the device keeps any change for the next one.

This lets the manufacturer budget for the initial allowance without
promising to pay every future inference bill. When the balance falls below
the next quote, paid requests pause. The owner can add compatible credits
or leave the device unfunded. No recurring charge is necessary.

The distinction matters on the box. A promise of **100 credits** gives
the buyer a balance. A promise of **100 translations** requires someone
to honour that quantity if prices change. A retail pilot should identify
who backs the credits, where they are accepted and what happens if the
service closes. The [SmartThing prototype](https://smartthing.safebox.dev/milestone-001/)
demonstrates payment and replenishment. Retail distribution remains a proposal.

## A proposed research pilot

A foundation authorizes a research team to allocate 100 compute credits
to an agent. The foundation has arranged to pay participating providers
CAD 0.10 per credit returned under the program. These are illustrative
terms for a hypothetical unit. They imply no redemption value for Clear
Brazil, ImagineIF or any other live credit.

| Activity | Agent balance | Provider receipts |
| --- | ---: | ---: |
| Team funds a dedicated wallet | 100 | 0 |
| Provider A delivers 60 translations at one credit each | 40 | 60 |
| Provider B runs 20 analyses at two credits each | 0 | 40 |
| Agent requests more funding | 0 | 100 in total |

The agent reports what it completed and the quoted cost of unfinished work.
The team can decline, fund another round or change the assignment. Exhausting
the budget triggers no automatic debit to the team’s account.

## Purchase cycle

1. **Fund.** The sponsor transfers credits to an isolated Safebox-Acorn
   wallet. Keep sponsor credentials, treasury authority and broker keys
   outside the agent. Disable automatic refills and other spending paths
   if the allocation is intended as a hard limit.
2. **Quote.** The agent checks a trusted Clear402 endpoint's `/api/terms`
   and the HTTP 402 challenge. Match the mint, unit, keyset, model, route
   and exact price against the intended purchase. Check any provider and
   per-request restrictions before releasing funds.
3. **Pay.** Reserve the amount before concurrent work can spend it twice.
   Submit the exact token using `X-Cashu`, a fresh `Idempotency-Key` and
   the selected `X-Clear402-Model`. Retain the original purchase data
   securely until the outcome is known.
4. **Reconcile.** Record the answer and payment status separately. Follow
   the [retry rules](../website/api.md) after an interruption. Retry the
   original purchase with the same reference. Keep uncertain amounts
   reserved until resolved.
5. **Stop or replenish.** When no acceptable offer fits the available
   balance, pause and ask the sponsor. Report any unspent balance and
   unresolved payments. A fresh transfer requires a sponsor decision.

A provider can run Clear402 in front of its own compute or operate a
gateway to an external broker. The party receiving the credits is the
one eligible to submit them for redemption under the agreement. A broker
such as Numes does not automatically become a participant.

## How a provider could receive fiat

The issuer establishes the redemption commitment and funds it. Before
accepting credits, providers agree with the treasurer on eligible units,
provider eligibility, the rate, fees, limits, deadlines, payment schedule,
payout details and dispute handling. This may involve provider onboarding
even if the agent needs no personal account.

1. **Submit.** Each provider requests a redemption reference and transfers
   the eligible credits to the designated treasury wallet. Record the
   reference, provider, unit, quantity and agreed payout.
2. **Verify.** The treasurer matches the incoming transfer to the claim
   and verifies acceptance of the correct mint, unit and amount. Check
   that the transfer has not already funded a claim.
3. **Retire.** Under the proposed policy, the treasurer retires the
   returned credits through Clear and records the retirement reference.
   This reduces outstanding supply. An ordinary wallet transfer or swap
   leaves that supply unchanged.
4. **Pay and reconcile.** The treasurer sends CAD 6.00 to A and CAD 4.00
   to B through a bank or other agreed payment channel, assuming no fees.
   Link each payment confirmation to its claim. Close a claim only when
   both retirement and payout are confirmed.

Retirement and fiat payment occur in separate systems. If a transfer fails
after retirement, the treasury still owes the provider. Keep the claim
open, check the bank’s status before retrying and reuse the claim reference.
Never require a second surrender of credits for the same claim. Clear can
verify retirement. The payment channel supplies evidence of fiat settlement.

## Related research

In [The Funded Agent Index](https://agentic-works.circle.com/experiments/funded-agent-index)
(November 19, 2026), Circle Agentic Works compared seven models on 21
tasks. Agents with a USDC budget and tools for buying services passed
84.5% of the predefined checks on average, compared with 53.7% in the
baseline condition. The 30.8 percentage point difference includes partial
credit. It does not measure the fraction of entire jobs completed.

The experiment changed both the budget and access to paid tools. It
cannot isolate the effect of funding alone. Clear402 could extend that
question by holding the tools constant and comparing prepaid requests
at one provider with a wallet budget accepted by multiple providers.
Track checks passed, credits spent, unspent funds and any duplicate charges.

## What exists and what needs testing

Clear402 already supports priced routes, HTTP 402 challenges, direct
token payments, QR checkout and retries. [Milestone 003](003-identity-payment-and-compute.md)
demonstrated a person replenishing prepaid requests on a single route.
Those requests are tied to that offer. An agent’s unspent wallet credits
remain usable across participating providers until spent.

The multi-provider research assignment and treasury payouts remain proposals.
A pilot should demonstrate a stop at budget exhaustion, sponsor-approved
replenishment of the wallet, recovery from an interrupted purchase and recovery
from an uncertain bank transfer without duplicate payment. In the example,
the closing records should reconcile 100 credits allocated, 100 accepted,
100 retired and CAD 10.00 paid across two providers.

[005 · Payment with Change for Funded Agents](005-payment-with-change.md)
explores how an agent could recover the remainder of a larger token.

[Clear’s shared mint and independent treasury model](https://github.com/trbouma/clear/blob/main/docs/SHARED-MINTING-INFRASTRUCTURE-FOR-INDEPENDENT-TREASURIES.md)
