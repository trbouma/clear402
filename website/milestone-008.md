# Walletless Bitcoin Payments for AI Agents

**One token. Three answers. Eleven sats left.**

We gave an AI assistant 77 sats to spend on four writing prompts.
A sat, short for satoshi, is one hundred millionth of a bitcoin.
Each answer cost 21 sats, plus a one-sat fee to exchange the digital cash.
Who would pay for the fourth answer?

**Nobody did.** The assistant stopped with 11 sats left. It could keep
the change, but it had no way to draw more money from the sponsor’s wallet.

## Follow the change

In a live test on 21 December 2026, the assistant used Gemma 3 through
Clear402. It started with one digital cash token. Each time it paid,
the service returned a new token worth the change. That token paid for
the next answer.

| We asked for … | The assistant handed over | It got back |
| --- | ---: | ---: |
| A sentence about sunrise over a lake | 77 sats | **55 sats** |
| A haiku about rain on a window | 55 sats | **33 sats** |
| A description of wind in pine trees | 33 sats | **11 sats** |
| A sentence about snow | Nothing | **11 sats kept** |

Here’s what the second payment bought.

> Falling liquid slow,<br>
> Reflecting grey world within,<br>
> Peace in misty light.

The service collected **63 sats**. The mint, which checks and exchanges
the digital cash, collected **3 sats** in fees. We checked with the mint
that the remaining **11 sats** were still unspent. We also reopened the
assistant’s saved budget after each purchase and retrieved the same answer
again without paying twice.

## What does “walletless” mean?

The sponsor used a wallet to supply the money. The service used a wallet
to collect it. In between, the assistant needed only a small Python client
to check the price, keep its token safe and save the change.

The assistant could buy an answer without opening a customer account,
obtaining an API key or asking someone to scan a Lightning invoice.
The sponsor decided how much money to put within reach. Once the next
answer cost more than the assistant had, the decision returned to the sponsor.

## What should a sponsor know?

Anyone with a copy of a digital cash token may be able to spend it. The
service sees the change it returns. In this test we trusted the service
and reused the change directly. A sponsor can also move the remainder
into a wallet and exchange it for fresh digital cash. That can cost another fee.

This payment option is available to software through a configured
Clear402 API route. The browser chat keeps its existing payment choices.

[Compare the Clear credit test](milestone-007.md){ .md-button }
[Explore the payment API](api.md#cashu-sats-with-change){ .md-button }

[Read milestone 008 and the verification record](https://github.com/trbouma/clear402/blob/main/docs/008-walletless-bitcoin-payments-for-ai-agents.md)
