---
title: Credit Keys and Prepaid Intelligence
description: See how an AI assistant can buy an answer, return change and keep a provider’s API Key private.
---

# 025 — Credit Keys and Prepaid Intelligence

**An API Key grants access. A Credit Key carries value.**

Imagine giving an AI assistant enough money to buy two answers. It buys
one and hands you the change. You never have to give it access to your
account with the company running the model.

We tried this with [two Inference Credits from an OakGate wallet](milestone-010.md).
One answer from Mistral cost one credit. The other credit went back into
the wallet.

<picture>
  <source media="(max-width: 640px)" srcset="../assets/credit-keys-mobile.svg">
  <img src="../assets/credit-keys.svg" width="100%" alt="The agent reuses its API Key as the provider records usage on an account. With a two-credit Credit Key, the agent buys one answer and saves a new Credit Key worth one credit.">
</picture>

## What did the assistant hold?

We call it a **Credit Key**. In Clear402, it’s a Cashu token, a piece of
digital cash you can spend wherever those credits are accepted. Once a
purchase settles, the original key is spent. The assistant saves any
change as a new key for its next purchase.

We call this way of buying AI services **Prepaid Intelligence**. You can
fund a single answer, a week of morning briefings or help writing software.

| | Conventional API key | Credit Key |
| --- | --- | --- |
| What do I give the assistant? | Permission to use a service under an account or project. | A specific amount of spendable credit. |
| Where is the budget? | The provider tracks the account balance, bill or quota. | The assistant holds the value it can spend. |
| What happens after a purchase? | The assistant usually keeps the same key. | The service returns any change as a new Credit Key. |
| What happens when the budget runs out? | The account’s billing rules decide whether work continues. | The assistant needs more funds to buy another answer. |

An API Key can have a prepaid budget and spending limits too. The useful
question is **who holds the remaining value after each purchase?**

## Where does a Proof-Backed API Key fit?

The experiment above used direct payment. We later added a way for a
funder to deposit a Credit Key and give an app a **Prepaid Key**.
That key is a **Proof-Backed API Key (PBAK)**. The app can spend the
allowance while Clear402 holds the change. The funder keeps the separate
**Recovery Key** to close the session and collect unused credits.

[Compare the three keys](concepts.md) · [Follow 200 credits through Goose](milestone-034.md)

## How much work does one credit buy?

A model reads and writes small pieces of text called **inference tokens**.
An **Inference Credit** is what you spend. The provider sets the price.

When Goose built [The Curious Corner](milestone-023.md#the-curious-corner),
the provider charged four credits for each token written and let Goose
send input for free. Here’s how the second answer worked.

| | Inference Credits |
| --- | ---: |
| Goose presented a Credit Key worth | 90,000 |
| Qwen wrote 300 tokens at four credits each | −1,200 |
| **Goose kept a replacement Credit Key worth** | **88,800** |

Goose could use that change on its next assignment. A different price
would buy a different amount of work with the same allowance.

## Can both kinds of key work together?

Yes. The modified Goose client can pay Clear402 with a Credit Key while
Clear402 uses its upstream provider API key to reach OpenRouter. The operator keeps that account credential
private. A service like Taskwell can still ask you to sign in to see your
saved work.

A device can hold a Credit Key too. A manufacturer could give each
display ten credits for ten one-credit briefings. When the allowance
runs out, the owner can top it up.

**Protect a Credit Key like cash.** Someone with a copy could spend it
before you do. Load it through the app’s funding screen. Keep it out of chat
messages, prompts and screenshots. If a payment is interrupted, check
its status before trying to spend the same funds again.

[Follow two credits from wallet to answer and back](milestone-010.md){ .md-button .md-button--primary }
[Read the technical brief](https://github.com/trbouma/clear402/blob/main/docs/025-credit-keys-and-prepaid-intelligence.md){ .md-button }

[See how providers set prices](milestone-021.md) · [Explore the cost of inference](milestone-024.md)
