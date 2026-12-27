# 019 — Metered Inference and Usage-Based Settlement

## When the conversation costs more than the answer

Goose had **1,864 Inference Credits left** and one small job to finish.
It had already added a personal-best display to Memory Match. It still
needed to save a win and break ties by time. Why did Goose stop when
there was money left?

Every time an agent asks a model for help, it can send the instructions,
earlier exchanges, code and descriptions of its tools again. The model
charges for reading that material as well as writing the answer. Goose
estimated that the conversation had grown too large for the remaining
allowance. **It stopped before sending payment.**

We started a fresh conversation with DeepSeek V4.1 Flash 1017 through
Numes BTC. We described the functions already in the game and asked for
just the missing scoring logic. No tools or old conversation were needed.
We set a limit of 600 credits. **The answer cost 207.**

| What the 10,000-credit allowance bought | Spent | Left |
| --- | ---: | ---: |
| Repair the game so players could reveal cards, match pairs and restart | 4,559 | 5,441 |
| Build the personal-best display and most of the feature | 3,577 | 1,864 |
| Get the remaining scoring logic in a fresh conversation | 207 | **1,657** |

We applied the code locally, connected the display and fixed a problem
with selecting a card again after a mismatch. Six simulated games passed.
The personal-best feature used **3,784 credits** in total. The full
exercise used **8,343 credits**.

### What did changing the rates reveal?

We multiplied the coding rates by 100 to make small differences in usage
visible while keeping every payment in whole credits. At the experimental
rates, 1,000 input tokens cost 100 credits and 1,000 output tokens cost
400 credits. A model token is a small piece of text the model processes.

| DeepSeek turn | Input tokens | Output tokens | Credits charged |
| --- | ---: | ---: | ---: |
| Last successful turn in the long conversation | 5,042 | 237 | 599 |
| Focused request in a fresh conversation | 813 | 313 | 207 |

The second answer was longer and cost less. The two requests did different
jobs, so we cannot put an exact price on the savings from starting fresh.
The practical lesson is simple. **Save the work and carry forward only
what the next step needs.**

An earlier service error during the repairs required a different response.
Goose kept the payment reserved until verified cancellation released all
5,441 remaining credits. If a payment is pending, resolve it before
starting a new conversation.

[See the experiment settings](deployment.md#whole-credit-coding-experiment)

## Goose fixed a scoring bug for four credits

[Goose had seven credits left after building Memory Match](milestone-018.md).
In this earlier test at the original rates, could it use that change to fix a bug in a separate coding exercise?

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

Here is what the two scoring-bug responses would cost at different rates.
The **bold row** is the actual bill. The other rows are estimates using
the recorded token counts.

| Input rate per million tokens | Output rate per million tokens | Edit | Confirmation | Total credits |
| ---: | ---: | ---: | ---: | ---: |
| 500 | 2,000 | 1 | 1 | 2 |
| 750 | 3,000 | 1 | 1 | 2 |
| **1,000** | **4,000** | **2** | **2** | **4** |
| 2,000 | 8,000 | 3 | 3 | 6 |
| 100,000 | 400,000 | 106 | 109 | 215 |

At the 100× rates, the original scoring fix would have cost **215 credits**
for the same usage. Multiplying the rounded four-credit bill by 100 would
give 400. The difference shows how much rounding matters on small calls.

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
