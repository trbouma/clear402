# 019 — Metered Inference and Usage-Based Settlement

## Goose fixed a scoring bug for four credits

[Goose had seven credits left after building Memory Match](milestone-018.md).
Could it use that change to fix a bug in a separate coding exercise?

The scoring function gave players two extra points for every miss.
Three matched pairs and two misses earned **34 points instead of 26**.
Goose asked DeepSeek V4.1 Flash 1017 through Numes BTC to correct the
calculation and keep scores from falling below zero.

| What happened | Inference Credits spent | Credits left |
| --- | ---: | ---: |
| Goose started with its remaining allowance | 0 | 7 |
| DeepSeek requested an edit and Goose applied it locally | 2 | 5 |
| Goose sent back the result and DeepSeek confirmed the fix | 2 | 3 |

**All three scoring tests passed**, including the case where penalties
would have pushed the score below zero. Clear402 recorded two settled
responses. Goose showed three credits ready for the next assignment.

### Why the choice of tools mattered

The first attempt included descriptions of the full developer toolkit.
That made the request too large for the seven-credit allowance. Goose
stopped before sending payment. Giving it just one tool to edit the
scoring line let it finish the job with the same allowance.

Each response cost just over one credit before rounding. Clear402 rounded
each bill up to two credits, so the assignment cost four. The local edit
and test run carried no extra charge.

[Explore metered coding conversations](api-reference/chat-completions.md#metered-coding-conversations)

## How much work should one credit buy?

**Keep the unit simple. Let the rate reflect the economics of the service.**

A buyer can count whole credits when funding an agent and when checking
the change. Providers can adjust how much reading and writing each credit
buys by changing the rates for input and output tokens.

Here is what the same two Goose responses would cost at different rates.
The **bold row** is the actual bill. The other rows are estimates using
the recorded token counts.

| Input rate per million tokens | Output rate per million tokens | Edit | Confirmation | Total credits |
| ---: | ---: | ---: | ---: | ---: |
| 500 | 2,000 | 1 | 1 | 2 |
| 750 | 3,000 | 1 | 1 | 2 |
| **1,000** | **4,000** | **2** | **2** | **4** |
| 2,000 | 8,000 | 3 | 3 | 6 |

The two lowest rates give the same bill for this small fix. A longer
assignment could show a difference. To find a useful price, a provider
can try candidate rates against real usage and ask two questions. How
many jobs can someone finish with a seven-credit allowance? Does the
value of the credits earned cover the cost of serving those jobs and
leave a margin?

The pilot gives us a starting point. We can keep learning from real
assignments while every payment and every bit of change stays in whole
credits.

## OakGate sent ten credits and received eight back

In a separate trial, a buyer asked DeepSeek V4.1 Flash 1017 to explain one advantage of giving
a developer a prepaid AI allowance. The buyer set a **four-credit limit**
for the answer and paid with a ten-credit token from OakGate.

Clear402 sent the question and a sample conversation to DeepSeek through
Numes BTC. It returned the answer, an itemized receipt and a new token
worth eight Clear Brazil Inference Credits. The buyer pasted that token
into OakGate and accepted the change.

### Why did the answer cost two credits?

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

### How do we know the change arrived?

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
fixed-price chat call. In the OakGate example, the metered answer cost one credit more. Goose used a separate coding offer that supports tool calls.

!!! note "Choosing how much to send"
    The gateway temporarily holds the whole payment token. To keep six
    credits in your wallet, you could issue just four for the OakGate request.
    At the same price, you would receive two back and still have eight.

[Read the live test report](https://github.com/trbouma/clear402/blob/main/docs/019-metered-inference-and-usage-based-settlement.md){ .md-button .md-button--primary }
[Explore the metered API](api-reference/chat-completions.md#metered-inference){ .md-button }
