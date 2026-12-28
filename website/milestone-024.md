# 024 — The Economics of Prepaid Intelligence

**Goose spent 100,000 Inference Credits in 90 seconds. The model provider
billed us 1.63 US cents.**

Goose, a coding assistant, was trying to repair an arcade game. On each
turn it sent Qwen3 Coder the conversation so far and the results of its
tools. Reading all that material was enough to reach the spending limit
on every call. Ten calls emptied the allowance. The game still needed work.

So what was a credit worth? To answer that, we compared what the customer
paid with what it cost us to supply the answers.

## Two receipts for one purchase

The customer pays Clear402 in credits. We pay OpenRouter in dollars for
the model’s work. We matched **52 Qwen calls** from 27–28 December 2026
to completed Clear402 payments.

| What we measured | Result |
| --- | ---: |
| Inference Credits spent by Goose and Taskwell | **387,450** |
| OpenRouter fees for those same calls | **$0.0860436** |
| Input the model could reuse from its cache | **89%** |

The dollar figure covers model fees. To know whether the service earned
money, we would also need to know what the issuing treasury gives us for
the credits and what it costs to run the service.

## Why reading matters

A model handles small pieces of text called tokens. When an agent keeps
sending the same instructions, the provider can sometimes reuse work it
has already done. That is a **cache hit**. In our sample, reading a million
cached tokens cost $0.10, reading a million new ones cost $0.30 and writing
a million cost $1.00.

Even with the discount, the 52 calls cost **4.62 cents to read** and
**3.98 cents to write**. Four more Qwen responses reached their output
limit. OpenRouter charged another 0.67 cents for them, and we found no
matching Clear402 payment.

## What if customers paid only for writing?

Consider two real assignments. For this comparison, imagine charging one
credit for each token written and nothing for reading. The final column
shows what that rule would have collected.

| Assignment | Tokens read | Tokens written | OpenRouter fee | Simulated credits |
| --- | ---: | ---: | ---: | ---: |
| Taskwell builds The Curious Corner | 74 | 3,856 | $0.00388 | 3,856 |
| Goose resumes the arcade repairs | 124,958 | 1,236 | $0.01633 | 1,236 |

The game repairs cost us **over four times as much** as the homepage,
yet output-only pricing would collect **less than a third as many credits**.
The difference is how much work went into reading.

Across all 52 calls, the same rule would have collected **39,823 credits**.
A different offer that priced new input, cached input and output in
proportion to the observed model fees would have collected **86,068**.
Both estimates use the original token counts. The actual payments stand.

## A choice for providers

A provider might include reading in the price of writing to give customers
a simple way to budget. For an assistant that reads a project over and
over, the provider could instead discount reused input while still charging
for new material. Clear402 lets providers set those prices independently.
The customer can check the offer before spending the next credit.

[Read the full brief and cost breakdown](https://github.com/trbouma/clear402/blob/main/docs/024-the-economics-of-prepaid-intelligence.md){ .md-button .md-button--primary }
[Download the session totals (CSV)](assets/024-qwen-settlements.csv){ .md-button }

[Follow the arcade experiment](milestone-023.md) · [Compare provider rate sheets](milestone-021.md)
