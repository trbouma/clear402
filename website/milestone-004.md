# Funded Agents and Pay-Per-Use Services

## Fund the agent. Keep the authority.

Imagine asking an AI assistant to translate reports and buy analysis.
You have 100 credits to spend. You can set the same budget in two ways.

**Delegated spending** gives the assistant permission to charge your
account up to 100 credits. You can withdraw that permission to stop
future charges.

**Funded spending** gives the assistant 100 credits of its own. You can
send them to a separate wallet or hand the assistant a digital token.
It can pay anyone who accepts those credits. When they run out, it has
to ask for more.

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

## What if the assistant makes a mistake?

After the translations, the assistant could waste all 40 remaining credits.
Someone who copies its token could spend them first. You generally can’t
call those credits back. But the token gives the holder no way to charge
your account. To keep the allowance fixed, leave automatic top-ups off
and give the assistant no other way to draw funds.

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

In a [live test with two credits](milestone-006.md), an agent bought
one answer, refreshed its change and used it to buy a second answer.
It needed no wallet app. The research assignment across two providers
and the bank payouts described above are still proposals.

## From Funded Agents to Funded Things

What if the assistant fits in your pocket? In
[SmartThing’s Funded Things demonstration](https://smartthing.safebox.dev/milestone-001/),
a phone sent credits to a small display over Bluetooth. The display could
then buy answers over Wi-Fi, even after the phone left. It held the
allowance. The owner kept control of the wallet that funded it.

## Prepaid Intelligence

Imagine buying a pocket translator with **100 credits included**. At one
credit per translation, a weekend trip with 30 translations leaves 70
credits for the next trip. The translator checks the price each time it
asks for help. If the price changes, those 70 credits may buy more or
fewer translations.

The manufacturer could include that first allowance in the purchase
price. You decide whether to buy another when it runs low. A month in
the kitchen drawer costs nothing in translation fees.

[See how payments work](payments.md){ .md-button }
[Read the design brief](https://github.com/trbouma/clear402/blob/main/docs/004-funded-agents.md)
