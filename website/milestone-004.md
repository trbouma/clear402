# Funded Agents and Pay-Per-Use Services

**How much freedom would you give an AI assistant with a research budget?**

Imagine asking an assistant to compare dozens of reports. It can buy
translations from one service and analysis from another. You give it
100 credits in a separate digital wallet. You keep the keys to your
organization’s accounts.

**You fund the assistant once. It pays for each service as it goes.**
When the wallet runs out, the assistant has to ask you for more.

[![A delegated agent uses account permissions. A funded agent spends from its own wallet, going from 100 credits to 40 to zero.](assets/funded-agents.png)](assets/funded-agents.png)

[View the full-size infographic](assets/funded-agents.png)

## Why pay one request at a time?

Suppose you prepay for 100 translations and only need 60. The 40 unused
translations won’t buy an analysis from another service. If you put 100
credits in the assistant’s wallet instead, it can buy just the translations
it needs. The remaining credits can go to any provider that accepts them.

Clear402 lets a service publish its price and ask for payment when the
assistant makes a request. The assistant can check the offer before it
spends anything.

## What 100 credits could buy

<div class="clear-grid" markdown>
<div class="clear-card" markdown>

### 100 credits to start

You fund the wallet once. The assistant can compare prices at services
that accept your credits. You can also set rules about which services
it may use.

</div>
<div class="clear-card" markdown>

### 40 credits left

The assistant spends 60 credits on 60 translations. It still has 40
credits to spend with a different provider. It can switch without asking
the first provider for a refund.

</div>
<div class="clear-card" markdown>

### 0 credits left

A second provider charges two credits per analysis. After 20 analyses,
the assistant stops and reports what it finished. You decide whether to
fund another round.

</div>
</div>

The difference is who controls the next payment. With delegated access,
an assistant can charge an account within the permissions you set. A
funded assistant spends from its own wallet. The budget holds as long as
the assistant has no other way to spend your money or refill the wallet.

## How does the provider get paid?

Suppose a research foundation promises participating providers **10 Canadian
cents for each credit they return**. The foundation sets aside the money
and agrees on the terms with providers in advance.

| Provider | Credits returned | Bank payment |
| --- | ---: | ---: |
| Translation service | 60 | CAD 6.00 |
| Analysis service | 40 | CAD 4.00 |
| **Total** | **100** | **CAD 10.00** |

Each provider sends the credits it collected to the foundation’s treasurer.
The treasurer checks the transfer, takes the credits out of circulation
and pays the provider in Canadian dollars through the bank. If a bank
payment fails, the treasurer still owes the provider that money.

The agent never needs the foundation’s bank details. The provider may
need to register with the treasury to receive a payout.

!!! note "Could I cash out any Clear credit?"
    Only if the issuer offers redemption and you qualify under its terms.
    The Canadian dollar rate above is fictional. Each issuer decides what
    it promises. Clear402 does not exchange credits for money.

## Does a budget help an agent do better work?

[Circle Agentic Works tested this question](https://agentic-works.circle.com/experiments/funded-agent-index)
across seven AI models and 21 tasks. With a budget and tools to buy
services, agents passed about **85% of the checks**, up from **54%**.
A task could pass some checks and fail others. The study tested the
budget and the tools together.

The question for this pilot is whether the freedom to spend a budget
across several providers helps an assistant finish more work for the
same number of credits.

## What works today?

Clear402 already lets a buyer check a price and pay for an answer.
In a [live trial](milestone-003.md), a person used Clear Brazil credits
to buy more questions for one model. The funded agent would keep its
budget in a wallet and choose where to spend it one request at a time.

The automated purchases and bank payouts in this story are proposals for
a future pilot.

What if the assistant holds one ten-credit token and a translation costs
only one? [Explore the proposal for payment with change](milestone-005.md).

[See how payments work](payments.md){ .md-button }
[Read the design brief](https://github.com/trbouma/clear402/blob/main/docs/004-funded-agents.md)
