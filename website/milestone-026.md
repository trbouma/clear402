---
title: Automatic Model and Rate Discovery
description: Follow one prepaid allowance as Goose buys a fixed-price answer from Mistral Small and a metered answer from Qwen3 Coder.
---

# 026 — Automatic Model and Rate Discovery

**Can you switch AI models and pay with the change from your last answer?**

We gave Goose, an AI coding assistant, the same job twice. Write a
JavaScript function that calculates compound interest when someone
adds money every month. Include a short example.

Goose had **972 Inference Credits** left on a [Credit Key](milestone-025.md).
We chose two models that accepted those credits. Goose looked up what
each one could do and how it charged.

## Two answers, one allowance

<picture>
  <source media="(max-width: 760px)" srcset="../assets/goose-discovery-mobile.svg">
  <img src="../assets/goose-discovery.svg" width="100%" alt="Goose starts with 972 credits. Mistral Small charges 1 credit per call. Goose uses the 971-credit change to pay Qwen3 Coder for 210 output tokens and receives a new Credit Key worth 761 credits.">
</picture>

**Mistral Small charged a flat fee.** One credit bought the answer.
Goose received a new Credit Key worth 971 credits in change.

**Qwen3 Coder charged for what it wrote.** Goose paid with the change
from Mistral. Qwen read 775 tokens and wrote 210. Tokens are small
pieces of text. Reading was free under this offer, and each output
token cost one credit.

We set a maximum of 500 credits for Qwen’s answer. It used 210.
Goose saved the remaining **761 credits** for another task.

## What happened when the service was busy?

For a while, Goose showed all 971 credits as reserved. That was the
value of the key it had handed over. The final price was still unknown.

After a verified cancellation and a retry, the provider was still busy.
We asked Goose to recover the pending request. The answer came back,
and the payment record showed **one charge of 210 credits** for Qwen.

## Who chooses what?

We chose the models. Goose checked which offers supported coding tools,
which credits they accepted and how long an answer they could return.
Mistral allowed up to 4,096 output tokens. Qwen allowed up to 16,384,
and our spending limit brought that down to 500 for this request.

We could switch models without buying more credits or giving Goose
an OpenRouter API Key. Each time, Goose took the change forward.

[How Credit Keys work](milestone-025.md){ .md-button .md-button--primary }
[Read the technical brief](https://github.com/trbouma/clear402/blob/main/docs/026-automatic-model-and-rate-discovery.md){ .md-button }

[Explore model offers](api-reference/models.md) · [How providers set prices](milestone-021.md)
