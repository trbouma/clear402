# Two credits out, one credit back

**Can you give an AI assistant a small budget and get the change back?**

We tried it on 21 December 2026. A wallet holder gave an assistant two
Inference Credits from Clear Brazil. The assistant bought one answer
through Clear402. The wallet holder then put the unused credit back into
the same OakGate wallet.

## Follow the two credits

| Where the credits went | Credits |
| --- | ---: |
| Handed to the assistant | **2** |
| Paid for one Mistral answer | **1** |
| Paid in fees | **0** |
| Returned to the original wallet | **1** |

### 1. Give the assistant a budget

In OakGate, the wallet holder chose **Send payment → Issue token** and
selected two Inference Credits. A token is a piece of digital cash.
Tapping its QR code copied it to the clipboard for the assistant’s
payment software.

That gave the assistant two credits to spend. The rest of the wallet
stayed out of reach.

### 2. Buy one answer

We asked the assistant a question about the experiment itself.

> In one short sentence, what is a funded AI agent?

Clear402 quoted one credit. The assistant’s software checked the price,
handed over the two-credit token and received an answer from Mistral
through OpenRouter. Alongside the answer came a new token worth one credit.

### 3. Bring the change home

The software put the change on the clipboard. In OakGate, the wallet
holder chose **Scan → Paste from clipboard → Review Code**, checked the
amount and issuing mint, then tapped **Accept**.

We matched the exact change token to the completed deposit. We also
checked that Clear402 recorded a single purchase. **The wallet holder
spent one credit, and the assistant had nothing left to spend.**

## Why this matters

A sponsor can pay for a task without sharing a wallet login or handing
over an API key. Clear402 handles the relationship with the model
provider. The assistant only needs the funds it has been given.

In this test a person chose when to fund the assistant and when to take
the change back. The same credit could instead have paid for
[a second answer](milestone-007.md#two-paid-answers-and-a-third-request).

!!! warning "Treat a copied token like cash"
    Anyone who gets a copy may be able to spend it. Use a private payment
    field, keep tokens out of chat prompts and redeem the change promptly.

[Explore the API](api-reference/overview.md){ .md-button .md-button--primary }
[Read the verification record](https://github.com/trbouma/clear402/blob/main/docs/010-oakgate-clear402-funded-agent-round-trip.md){ .md-button }
