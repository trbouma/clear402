# 019 — Metered Inference and Usage-Based Settlement

**Could you pay for how much an AI reads and writes, while deciding in advance how much it can spend?**

When [Goose built Memory Match](milestone-018.md), asking to create an empty
file cost one credit. Writing the entire game also cost one credit. That
made the bill easy to follow. The two answers took very different amounts
of work.

Metered pricing would give providers another way to sell AI services and
buyers a way to put a ceiling on each request.

!!! note "Opt-in pilot · Off by default"
    Clear402 currently offers DeepSeek V4.1 Flash 1017 through Numes BTC
    at **one Inference Credit per successful call**. The example below
    illustrates a separate pricing option. These rates are hypothetical.
    The [metered API](api-reference/chat-completions.md#metered-inference)
    has been tested with simulated usage and payments. Live validation is pending.

## A code review with a ten-credit limit

Imagine you give a coding assistant 100 Inference Credits for a project.
You ask it to review a file and tell it to spend **at most 10 credits**
on this review. It checks the rates and how much of an answer will fit.

AI providers measure text in small pieces called *tokens*. Input includes
the file, your instructions and any conversation history sent with them.
Output is what the model generates. A million tokens is the unit used to
advertise the rate. You can buy a much smaller amount.

| What the model does | Rate per million tokens | Your usage | Cost |
| --- | ---: | ---: | ---: |
| Reads the request | 1,000 credits | 2,000 tokens | 2 credits |
| Writes the review | 4,000 credits | 1,500 tokens | 6 credits |
| **Total** | | | **8 credits** |

The assistant sends its 100-credit payment token. Clear402 returns the
review and a new payment token worth **92 credits**. The two unused
credits from the ten-credit limit are already part of that 92.

The receipt would show the counts and rates so you could check the bill.
Clear402 would add the two costs and round up once to a whole credit.
Even a very short successful answer would cost at least one credit.

## Who holds the money?

A payment token is digital cash. Whoever has it can spend it. A spending
limit tells Clear402 how much it may charge, but the gateway still handles
the entire token you send.

If you prefer to keep 90 credits out of reach, give the assistant only
10 for the review. It would get 2 back. Either way you have 92 left.

## When would you choose each price?

A fixed price makes it easy to budget for a daily briefing. Metering could
suit a coding assistant that alternates between short questions and long
reviews. A longer response could cost more, so compare the rates and set
a limit before you agree.

If a connection drops, the assistant needs to check the original purchase
before spending again. Once payment is confirmed, it should be able to
retrieve the same answer and change without a second charge.

[Read the settlement design](https://github.com/trbouma/clear402/blob/main/docs/019-metered-inference-and-usage-based-settlement.md){ .md-button .md-button--primary }
[See how payment with change works](milestone-005.md){ .md-button }
