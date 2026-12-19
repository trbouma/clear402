---
title: Clear402
---

<section class="clear-hero" markdown>

<img class="clear-hero-mark" src="assets/logo.svg" alt="Clear402">

# Clear402

<p class="clear-tagline">One question. One payment. A model you choose.</p>

<p class="clear-intro">Pay for a single AI request with Clear Mint Notes. The chat shows the issuer, price and model before you decide to spend.</p>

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

When [QR checkout](deployment.md#oakgate-qr-checkout) is available, scan the code with OakGate Wallet and approve once. You can also paste an exact-price token or, when [Lightning](deployment.md#lightning-checkout) is enabled, scan a 21-sat invoice with your Lightning wallet.

</div>
<div class="clear-card" markdown>

### 3. Receive the answer

Keep the chat open. A confirmed QR payment starts your question automatically. For pasted tokens, the operator can enable early replies while payment settles.

</div>
</div>

Clear402 is an experimental application in the [Mainstay family](family.md).
The issuer controls the Mint Notes. The gateway operator sets the price and
chooses which models to offer. A wallet timeout can leave settlement uncertain. [Review recovery steps](api.md) before using anything of value.

[View the source](https://github.com/trbouma/clear402){ .md-button }
