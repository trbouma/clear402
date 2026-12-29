---
title: Self-Hosted Prepaid Intelligence
description: How Goose spent 184 Inference Credits building a countdown timer with Qwen3 8B running on our own GPU.
---

# 027 — Self-Hosted Prepaid Intelligence

**Can you sell AI answers from your own GPU?**

We put a model on a computer called Boumster and gave Goose, an AI
coding assistant on a Mac, a small job.

> Build a five-minute countdown timer in one web page. Give it cyan
> digits on a dark background, Start, Pause and Reset buttons, and
> turn the digits red when time runs out.

Goose had **563 Inference Credits** left on a [Credit Key](milestone-025.md).
It spent **184** and kept **379** for the next job.

## One job, two purchases

**First, write the page.** Qwen3 8B sent Goose the code and a request
to save it. We approved the write, and Goose created `timer.html` on
the Mac. The answer cost 153 credits. Clear402 returned a new Credit Key
worth 410 credits in change.

**Then, confirm the work.** Goose used that change to tell Qwen the file
had been saved. The short confirmation cost another 31 credits.

| What Goose bought | Tokens Qwen wrote | Credits spent | Credits left |
| --- | ---: | ---: | ---: |
| Code and file-write request | 305 | 153 | 410 |
| Confirmation | 61 | 31 | 379 |

We set the price at **one credit for every two tokens written**.
Tokens are small pieces of text. Reading was free, and each answer
rounded up to the next whole credit.

## Making room for the reply

On the second call, Goose sent the earlier code and the result of
saving it. Its remaining credits could buy 820 more tokens, but
Clear402’s size check left room for only 609. Goose automatically
asked for the shorter reply. Qwen used just 61, and Goose paid for
those 61.

## Where the AI ran

Boumster ran Qwen3 8B on its own graphics card using Ollama. Clear402
ran on a second computer, Beelink, and handled pricing, payments and
change. Goose could buy answers from this setup with the same kind
of Credit Key it had [used with models on OpenRouter](milestone-026.md).

That gives a provider a way to sell access to its own hardware. The
provider sets the price. The customer brings the credits.

The payment records tell us what the answers cost. We still needed
to check the result. In this first version, the timer kept counting
past zero.

[How providers offer prepaid intelligence](provider-guide.md){ .md-button .md-button--primary }
[Read the technical brief](https://github.com/trbouma/clear402/blob/main/docs/027-self-hosted-prepaid-intelligence.md){ .md-button }
