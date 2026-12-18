---
title: Clear402
---

<section class="clear-hero" markdown>

<img class="clear-hero-mark" src="assets/logo.svg" alt="Clear402">

# Clear402

<p class="clear-tagline">One question. One payment. A model you choose.</p>

<p class="clear-intro">Pay for a single AI request with Clear Mint Notes. The chat shows the issuer, price and model before you decide to spend. The gateway asks Ollama for an answer once Acorn confirms payment.</p>

[Run with Docker](deployment.md){ .md-button .md-button--primary }
[Choose a mint](routes.md){ .md-button }
[Explore the API](api.md){ .md-button }

</section>

## From a question to an answer

<div class="clear-grid" markdown>
<div class="clear-card" markdown>

### 1. Review the price

Choose a route and ask a question. HTTP 402 tells your wallet which unit and amount the gateway accepts.

</div>
<div class="clear-card" markdown>

### 2. Pay with Mint Notes

Export the exact amount from your wallet. Acorn accepts the payment through the configured Clear mint.

</div>
<div class="clear-card" markdown>

### 3. Receive the answer

Ollama receives your question. A retry with the original payment and retry ID returns the saved answer.

</div>
</div>

Clear402 is an experimental application in the [Mainstay family](family.md).
The issuer controls the Mint Notes. The gateway operator sets the price and
chooses which models to offer. An accepted payment can outlive a model
failure. [Review recovery steps](api.md) before using anything of value.

[View the source](https://github.com/trbouma/clear402){ .md-button }
