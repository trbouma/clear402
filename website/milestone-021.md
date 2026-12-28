# 021 — Clear402 as a Reference Implementation for Inference Providers

**What if you could buy one answer without opening an account with the company that runs the model?**

A small screen on a desk needs a world briefing. Its owner has already
loaded credits. The screen asks for the latest edition, pays one credit
and displays the result. Nobody has to type a password or install a
provider’s API key on the device.

At [compute.safebox.dev](https://compute.safebox.dev/), we play the part
of the inference provider. We decide what to sell, which credits to
accept and what each service costs. Clear402 is the working example
another provider can study and adapt.

## Where does the intelligence come from?

| We can… | Example |
| --- | --- |
| Run a model on our own hardware | Gemma 3 through Ollama |
| Buy compute with a dollar balance | Mistral Small through OpenRouter |
| Buy compute with bitcoin | DeepSeek Flash through Numes BTC |

The buyer chooses an offer and pays in a credit we accept. We handle
the cost of supplying the answer. A provider with its own hardware
could offer the same payment option directly to its customers.

## What does the customer get back?

In a live test, the Goose coding assistant asked DeepSeek how to begin
a dashboard repair. The model asked to inspect a file. That first step
used 1,902 input tokens and 61 output tokens. At one credit per token,
the arithmetic was simple.

| Presented | Spent | Returned for the next step |
| ---: | ---: | ---: |
| 80,000 credits | 1,963 credits | **78,037 credits** |

Goose saved the change automatically. The payment covered one response.
Finishing the repair would take more work. That distinction matters when
choosing between a fixed price for a briefing and a usage-based price for
coding.

## Three calls to build a Bitcoin Savings Dashboard

Goose finished the dashboard using **Qwen3 Coder 480B through OpenRouter**
for **16,361 Inference Credits**. It started with 60,564 credits and
automatically reused the change from each step. Nobody had to approve
another payment or put an OpenRouter key into Goose.

| Step | Credits spent | Balance after payment |
| --- | ---: | ---: |
| First call | 1,700 | 58,864 |
| Second call | 7,180 | 51,684 |
| Third call | 7,481 | **44,203** |

Across the three calls, Qwen read 12,178 tokens and wrote 4,183. Each
token cost one credit. Goose’s final balance matched all three receipts.

**Why did pass-through help?** An earlier attempt stopped mid-answer
because the system had set aside too much of the budget for reading the
request. With pass-through, Qwen could write up to 16,384 tokens per
call. Goose still had a spending limit of 10,000 credits on each call.
The provider covers any usage above that limit. All three calls came in
under it, even though the complete assignment cost more than 10,000 credits.

## Normalizing Inference Costs Through a Common Credit Unit

**One balance can buy work from several models.** Imagine an agent
drafting a report with a small model and asking a more expensive model
to check the reasoning. It can pay for the review with change from the
draft. The customer only needs one kind of credit.

A token is a small piece of text the model reads or writes. A credit is
what the customer spends. The provider can price three activities separately.
The model reads new material, reuses earlier input when available and
writes an answer.

### Example provider rate sheet

These illustrative prices assume all five models accept the same Inference
Credit. They are separate from the live offers at compute.safebox.dev.

Rates are in **credits per million tokens**. Cached input is the part of
the prompt the provider reports reusing. A token counts in only one column.

| Model | Uncached input | Cached input | Output |
| --- | ---: | ---: | ---: |
| Gemma 3 1B | 10,000 | 1,000 | 20,000 |
| Llama 3.1 8B | 50,000 | 5,000 | 100,000 |
| Mistral Small 24B | 100,000 | 10,000 | 400,000 |
| DeepSeek Flash | 1,000,000 | 1,000,000 | 1,000,000 |
| Premium reasoning model | 2,000,000 | 200,000 | 8,000,000 |

### How far would 100,000 credits go?

Assume every call uses 2,000 uncached input tokens and 500 output tokens.
Each row shows how many complete calls the same starting balance could
buy if spent entirely on that model.

| Model | Credits per call | Calls | Credits left |
| --- | ---: | ---: | ---: |
| Gemma 3 1B | 30 | 3,333 | 10 |
| Llama 3.1 8B | 150 | 666 | 100 |
| Mistral Small 24B | 400 | 250 | 0 |
| DeepSeek Flash | 2,500 | 40 | 0 |
| Premium reasoning model | 8,000 | 12 | 4,000 |

For example, Mistral reads two blocks of 1,000 tokens for 200 credits
and writes half a block for another 200. Clear402 adds the costs and
rounds up once to a whole credit.

The customer can also mix models. A Mistral draft costs **400 credits**.
A premium review of the same size costs **8,000 credits**. That leaves
**91,600 credits** for the next assignment.

## What should a repeat customer pay?

Imagine asking a coding assistant to change one detail on a homepage.
It needs to read the project again, but the provider has already processed
most of it. Should you pay full price to read those same lines again?

When Goose built [The Curious Corner](milestone-023.md#the-curious-corner),
Qwen3 Coder read **6,267 tokens** on its second call. The provider reused
6,208 from its cache. Only 59 were new. Qwen wrote 300 tokens.

Here is what that one answer would cost under three offers for the same
model and the same Inference Credits.

| What the provider offers | What the customer pays | Credits |
| --- | --- | ---: |
| Uniform pricing | One credit for every token read or written | 6,567 |
| Discount for reuse | One credit per new or written token, one per ten cached tokens | 980 |
| Output only | Reading is free, writing costs four credits per token | **1,200** |

**The output-only offer was the one Goose used.** The other two rows
show how a provider can compare prices using the same receipt. In this
case, a cache discount would have been cheaper than free reading because
the price of writing was lower.

The spending limit mattered too. The first answer was long enough to
cost 17,484 credits. The provider capped the charge at 10,000 and covered
the excess. Goose finished the homepage for **11,200 credits** and kept
**88,800** for another job.

A provider can reward customers who reuse large documents, sell coding
help by the amount written, or keep a fixed price for a packaged briefing.
Customers can check the price before each purchase and keep using the
same credits. Providers still need to cover the cost of reading and
writing, including work they choose to subsidize.

## Three customers for prepaid intelligence

- [SmartThing](https://smartthing.safebox.dev/) buys a briefing for a
  connected display. Its owner can replenish the allowance.
- [Taskwell](milestone-016.md) puts a working balance toward assignments
  and shows which models accept the available credits.
- [Goose](milestone-018.md) uses credits to write software and can spend
  the change on the next step.

## What could a provider offer?

Imagine selling 10,000 credits to a manufacturer that loads ten onto each
of 1,000 devices. The manufacturer can distribute those allowances before
it knows who will own each device. Customers can buy refills when they
run out. The provider can keep offering conventional API keys too.

The provider still has to price the service, protect its systems and
agree with the issuing treasury on what the credits are worth. Clear402
shows how to take payment and return change without provisioning a
customer account for every device.

[Explore the provider guide](provider-guide.md){ .md-button .md-button--primary }
[Read the full brief](https://github.com/trbouma/clear402/blob/main/docs/021-clear402-as-a-reference-implementation-for-inference-providers.md){ .md-button }
