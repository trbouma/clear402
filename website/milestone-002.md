# Milestone 002 · HTTP 402 in practice

**What can you buy with two ImagineIF credits?** In the Clear402 pilot,
you can ask Gemma 3 a question and take the answer to GPT-4.1 Nano for
a second opinion. Or you can spend both credits on one question for
Gemini 2.5 Flash-Lite. You can make that choice without opening an
account with any of the model providers.

The first [Clear402 milestone](payments.md) gave people three ways to pay for
a question. This milestone gives them a choice of **what to buy** with the
same credit.

## One credit, three models

These were the published prices at the milestone. Each row gives two
ways to pay for one answer. You choose one currency.

| Model | Runs through | ImagineIF credits | Lightning |
| --- | --- | ---: | ---: |
| Gemma 3 | Local Ollama | 1 | 21 sats |
| GPT-4.1 Nano | OpenRouter | 1 | 21 sats |
| Gemini 2.5 Flash-Lite | OpenRouter | 2 | 42 sats |

The operator doubled the Gemini price to demonstrate different rates.
It doesn't imply that Gemini costs twice as much to run or that a credit
is redeemable for 21 sats. The operator sets each price independently.

[Compare current prices](https://compute.safebox.dev/rates){ .md-button .md-button--primary }

## What happens when you press Send?

For a pay-as-you-go question, the first request carries no payment.
Clear402 replies **HTTP 402 Payment Required**. That response gives a
wallet or application a chance to check the price before spending.

1. **Review the offer.** The chat shows the model, accepted credits and
   Lightning price from the rate sheet. The 402 response carries the
   exact credit payment request.
2. **Choose how to pay.** Scan a Clear request with OakGate, scan a
   Lightning invoice, or supply an exact-price Clear token. Software
   can attach the token directly when it retries the HTTP request.
3. **Receive the answer.** For QR payments, Clear402 confirms the matching
   wallet receipt before running the model. For direct tokens, it checks
   the proofs first. The pilot can return an answer while settlement
   finishes in the background.

The status code signals that payment is needed. Clear402 defines how the
client finds the price, supplies payment and recovers an answer. An
application needs to understand those details to pay automatically.

## What the pilot demonstrated

In one live trial, a user prepaid for **five questions** with Clear Credits.
Clear402 recorded five completed answers on the GPT-4.1 Nano route and
zero requests remaining. The operator later moved that model to ImagineIF
Credits and added the other model choices shown above. The published Gemini
price and payment challenge were verified. A paid Gemini answer was outside
that check.

The roles are distinct. A **community** decides who receives credits.
A **service operator** decides which credits to accept and sets prices.
The **holder** chooses which model to use and whether to pay in credits
or sats. The operator manages the commercial provider account. When you
choose OpenRouter, your question and recent conversation go to external
providers.

!!! note "Trying the pilot"
    Keep the tab open if you prepay. Unused requests belong to the selected
    model and credit route. Switching models starts a fresh conversation.
    If a payment is uncertain, [check the original order](payments.md#paid-but-still-waiting)
    before paying again.

## What comes next?

In the [Mainstay](family.md) Cascade methodology, the pilot has demonstrated
**Possibility** and **Feasibility**. **Scalability** asks how the gateway
handles simultaneous payments and interrupted sessions. **Usability** asks
whether someone can compare prices and recover a paid answer without help.

A new possibility is an automated buyer. Imagine giving a translation
agent a budget of five credits and a limit of one credit per request.
It could check a 402 quote, decline the two-credit offer, pay for an
approved one and retrieve the translation. A retry would reuse the original
payment reference. That budget decision is a proposed experiment.

[Try Clear402](https://compute.safebox.dev/) · [Explore the HTTP API](api.md)
