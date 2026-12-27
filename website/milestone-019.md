# 019 — Metered Inference and Usage-Based Settlement

**OakGate sent 10 Inference Credits. One AI answer cost 2. The same wallet received 8 back.**

A buyer asked DeepSeek V4.1 Flash 1017 to explain one advantage of giving
a developer a prepaid AI allowance. The buyer set a **four-credit limit**
for the answer and paid with a ten-credit token from OakGate.

Clear402 sent the question and a sample conversation to DeepSeek through
Numes BTC. It returned the answer, an itemized receipt and a new token
worth eight Clear Brazil Inference Credits. The buyer pasted that token
into OakGate and accepted the change.

## Why did the answer cost two credits?

AI providers count small pieces of text called *tokens*. The model read
the instructions, earlier conversation and question. It then generated an
answer. Clear402 priced those two parts separately.

| What DeepSeek did | Model tokens | Rate per million | Cost in credits |
| --- | ---: | ---: | ---: |
| Read the input | 1,204 | 1,000 credits | 1.204 |
| Generated the output | 78 | 4,000 credits | 0.312 |
| **Total** | **1,282** | | **1.516** |

Clear402 added the two costs and rounded up once to **2 credits**.
The four-credit limit was the most the buyer had agreed to pay.
Subtracting the actual charge from the ten credits sent left **8 credits
in change**.

A model token measures usage. A payment token carries value. The buyer
needed just one payment token for the entire request.

## How do we know the change arrived?

Clear402 recorded one settled purchase. Clear Brazil confirmed the change
was available to spend. After the buyer accepted it, OakGate matched the
exact change token to one completed deposit in the original wallet.
The buyer could use those eight credits again from OakGate.

## When would you choose metered pricing?

When [Goose built Memory Match](milestone-018.md), each answer cost one
credit, whether it created an empty file or wrote the game. That makes
fixed pricing easy to budget.

Metering lets the price vary with the work. A long conversation can make
even a short question more expensive. Output can also include reasoning
tokens beyond the words you see. Check the rates and set a ceiling before
you approve a request.

The same DeepSeek model remained available at one credit per successful
fixed-price call. In this trial the metered choice cost one credit more.

!!! note "Choosing how much to send"
    The gateway temporarily holds the whole payment token. To keep six
    credits in your wallet, you could issue just four for this request.
    At the same price, you would receive two back and still have eight.

[Read the live test report](https://github.com/trbouma/clear402/blob/main/docs/019-metered-inference-and-usage-based-settlement.md){ .md-button .md-button--primary }
[Explore the metered API](api-reference/chat-completions.md#metered-inference){ .md-button }
