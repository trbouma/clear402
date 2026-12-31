---
title: Sell prepaid inference alongside API access
description: Pre-sell inference credits to a dealer and let them distribute access without issuing an API key to every buyer, agent or device.
---

# Sell prepaid inference alongside API access

**Get paid upfront. Let partners handle distribution. Keep your API keys private.**

A device maker orders 10,000 inference credits for 1,000 devices. You
collect one wholesale payment before the first device ships. The maker
loads each device with its own ten-credit token and sells refills through
its retail partners. You can serve the first request from every device
without creating 1,000 accounts or putting a reusable API key in firmware.

<picture>
  <source media="(max-width: 640px)" srcset="../assets/provider-distribution-mobile.svg">
  <img src="../assets/provider-distribution.svg" width="100%" alt="A manufacturer pays an inference provider upfront for 10,000 credits and loads a separate ten-credit token onto each of 1,000 devices.">
</picture>

[Read the provider integration plan](https://github.com/trbouma/clear402/blob/main/docs/014-provider-integration.md){ .md-button .md-button--primary }

[Inside the working Clear402 pilot](milestone-021.md) · Follow a real purchase from allowance to change.

## Who should hold the change?

The manufacturer in this example distributes **Credit Keys**. Each device
holds transferable value and saves any change from its own purchases.

For an app that already accepts an API key, a sponsor can deposit a Credit Key
and give the app a **Prepaid Key**. This is a **Proof-Backed API Key (PBAK)**.
The operator holds dedicated proofs and retains the change for that session.
The sponsor keeps the **Recovery Key** to close the session and collect unused
credits. A leaked Prepaid Key can consume later top-ups too.

[Compare the three keys](concepts.md) · [See the Goose session test](milestone-029.md)

## What do you gain over provisioning API keys?

An API account can already be prepaid. The extra benefit is that your
partner can divide and distribute the purchasing power independently.
You agree on a price and service limits with one buyer. That buyer decides
who gets credits, how many they receive and when to replenish them.

| Provider task | With conventional account API keys | With prepaid credit packs |
| --- | --- | --- |
| Make the sale | Set up accounts or key allocations for recipients. | Sell a batch to a dealer, sponsor or manufacturer before recipients are known. |
| Reach customers | Arrange secure key delivery or support a partner’s proxy. | The partner handles retail checkout, token delivery and first-line support. |
| Limit spending | Configure quotas and monitor usage against an account. | Each holder can spend the credits they receive. Further purchases require more funds. |
| Handle a lost device | Identify and revoke its key, then provision a replacement. | No provider key needs replacing. A copied token can expose the device’s remaining allowance. |
| Sell more service | Adjust the account balance or spending authorization. | The partner sells a refill through its existing channels. The device keeps the same software. |

**What happens if someone copies a token?** A thief who spends a fresh
ten-credit token first can take all ten credits. The token gives them no
access to the other 999 devices’ balances, the dealer’s account or future
refills. This assumes the maker loads a distinct token on each device
and protects the refill channel. Bearer credits need secure delivery and
storage, and a lost token may be unrecoverable.

The provider still protects its gateway, service credentials and receiving
wallet, checks payments, limits abuse and delivers the prepaid service.
The dealer takes on distribution without ever receiving the provider’s
inference key.

You can keep metering every request internally and choose which models
and answer lengths to offer at a fixed price.

!!! note "Proposed pilot"
    Clear402 has handled paid requests with locally hosted models and
    external inference services. The device example and sample prices
    illustrate how a provider could package those capabilities.

## Follow ten credits through one request

One of the manufacturer’s devices is ready to ask its first question.
It holds a single ten-credit token. The provider offers an answer for one credit.

<picture>
  <source media="(max-width: 640px)" srcset="../assets/provider-change-mobile.svg">
  <img src="../assets/provider-change.svg" width="100%" alt="A device sends a request with a ten-credit token. The provider charges one credit for inference and returns the answer with a new nine-credit token to the same device.">
</picture>

1. **Choose.** The device checks the model, mint, price and change terms before sending value.
2. **Pay.** The device sends its question and the ten-credit token to the gateway. The gateway checks the payment and forwards only the inference request to the model.
3. **Receive.** After settlement, the device receives the answer and a new nine-credit token. It saves that token for the next purchase. The original token has been consumed.
4. **Reconcile.** The provider records one credit collected and the actual compute cost. The issuer accounts for the other nine credits still in circulation.

At the same price, the device can buy nine more answers before it needs
a refill. It can also spend the change with another provider that accepts
the same credit.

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
