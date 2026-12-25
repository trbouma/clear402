---
title: Sell prepaid inference alongside API access
description: A proposed Clear402 pilot for inference providers and neoclouds, using TensorX as a worked example.
---

# Sell prepaid inference alongside API access

**One customer buys 100 answers. A hundred people can use them.**

Imagine a college buying a pack of 100 short answers for a workshop.
It gives ten students ten credits each. One student asks a question
directly. Another gives a research agent three credits to prepare a
report. A third loads a credit onto a classroom display.

The college handles purchasing once. Students can use the provider’s
prepaid endpoint without registering with that provider. The college
never shares its API key. The provider gains a way to sell small amounts
of inference through institutions, dealers and device makers.

[Read the provider integration plan](https://github.com/trbouma/clear402/blob/main/docs/014-provider-integration.md){ .md-button .md-button--primary }

## What changes for a provider like TensorX?

[TensorX](https://docs.tensorx.ai/) already lets developers fund an account
and use a key to access models. Its [billing guide](https://docs.tensorx.ai/billing)
explains how input and output tokens determine cost. A provider could
keep that service and add a second way to buy a bounded answer.

| | Existing metered API | Proposed prepaid offering |
| --- | --- | --- |
| Who buys? | An account holder | A sponsor, dealer or end user buys a pack |
| What does the caller present? | A reusable API key | A spendable Cashu token in an accepted credit |
| What is priced? | Input and output tokens | A complete answer within published limits |
| Where is the remaining value? | In the provider account | With the holder, as a replacement token when change is due |

The provider can still meter every request internally. Its product team
decides which models and answer lengths it can offer at a fixed price.

!!! note "Proposed pilot"
    Clear402 has served paid requests through Ollama, OpenRouter and Numes.
    TensorX is an example of how another provider could participate.
    No TensorX integration or commercial arrangement is in place.

## Follow ten credits through one request

1. **Choose.** The student’s app finds an offer for one short answer at one credit. It checks the model, mint and price before sending value.
2. **Pay.** The app supplies a ten-credit token. The provider’s gateway checks the payment and sends the question to its inference service. The model never needs the student’s payment token.
3. **Receive.** After settlement, the student receives the answer and a new nine-credit token. The app saves the change for the next question. The original token has been consumed.
4. **Reconcile.** The provider records one credit collected and the actual compute cost. The issuer accounts for the other nine credits still in circulation.

A student could spend the change with another provider if it accepts the
same credit. A provider can also limit its offer to its own program.

## Who pays the provider?

**Provider-issued packs.** A dealer buys 100 credits from the provider
for an illustrative $8 and sells the pack for $10. The provider receives
the wholesale payment upfront and owes the promised service. Each credit
returned for an answer counts toward fulfilling that obligation. The
dealer’s $2 spread must cover distribution and support.

**Sponsor-issued credits.** A college may already issue credits of its
own. A provider could agree to accept them and periodically redeem them
with the college treasurer at a contracted rate. The agreement determines
who pays, in what currency and when. Clear402 handles the request and
credit payment. The parties arrange any bank transfer separately.

## What would a pilot require?

| Team | First deliverable |
| --- | --- |
| Product | Pick one text model, define a short answer, set input and output limits and publish a one-credit price. |
| Commercial | Recruit one sponsor. Agree on issuance, redemption, refunds, unused credits and support. |
| Engineering | Add a separate prepaid endpoint, connect the chosen model and publish its rate. Keep the provider credential on the server. |
| Operations | Cap spending and traffic. Test interrupted payments, verify recovery and reconcile every model call with its cost. |
| Privacy | Explain where prompts, answers and receipts are kept. A gateway that saves answers for recovery needs its own retention policy. |

Start with a single sponsor and a small pack. Measure how many recipients
get a first answer, what each successful answer costs including failures,
and whether every credit can be accounted for. Those results tell the
provider whether to expand distribution.

## Explore the working pieces

- [From one account to none](policy-briefs/accountless-inference.md) explains the distribution model.
- [A funded agent buys an answer and returns change](milestone-010.md) follows a working payment from OakGate through Clear402.
- [Model discovery](api-reference/models.md) and [chat completions](api-reference/chat-completions.md) describe the client interface.
- [014 · Provider integration plan](https://github.com/trbouma/clear402/blob/main/docs/014-provider-integration.md) maps the upstream adapter, example rate sheet, settlement risks and launch tests.
