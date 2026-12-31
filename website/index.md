---
title: Clear402
---

<section class="clear-hero" markdown>

<img class="clear-hero-mark" src="assets/logo.svg" alt="Clear402">

# Clear402

<p class="clear-tagline">One question. One payment. A model you choose.</p>

<p class="clear-intro">Ask a question, review the price and pay with Bitcoin Lightning or Clear credits.</p>

[Open the chat](https://compute.safebox.dev/){ .md-button .md-button--primary }
[Run with Docker](deployment.md){ .md-button }
[API reference](api-reference/overview.md){ .md-button }

</section>

## Choose how to pay

**Pay directly** with a Credit Key if your app can save the change.
**Fund a session** if your app expects an API key. Give it the Prepaid Key
and keep the Recovery Key to collect unused credits.

[Concepts and Terminology](concepts.md) explains how a Prepaid Key
works and who controls the balance after a purchase.

## For inference providers

[Sell prepaid intelligence alongside API access](provider-guide.md).
See how a neocloud could pre-sell 10,000 credits to one manufacturer
without provisioning API keys for 1,000 devices.

## 035 · Delegated Prepaid Keys and Hierarchical Purchasing Power

[Could your assistant hire help without giving anyone the ability to cash out?](milestone-035.md)
See how Clear402 could [manage proofs, not accounts](milestone-035.md#manage-proofs-not-accounts) as an assistant divides 100,000 credits among three workers.

## 034 · Proof-Backed API Keys (PBAK)

[Which key should you give an AI assistant?](milestone-034.md)
Goose spent 19 of 200 Inference Credits. See how we kept withdrawal authority
and collected the remaining 181 credits in OakGate.

## 033 · The Economics of Inference Failure, Retries and Settlement Risk

[Who pays when the answer never arrives?](milestone-033.md)
Goose completed 17 calls without delivering the PDF. See how much the customer spent and what the provider paid for retries.

## 032 · Prepaid Generative Media

[How did Clear402 price a vector illustration at 573 credits?](milestone-032.md)
We verified the charge by counting the text in the SVG from Recraft V4.
In Goose Desktop, Claude Sonnet 4.6 called GPT Image 2 to illustrate a winter
village. The image cost 4,900 Inference Credits and opened in macOS Preview.

## 031 · Token Estimation and Context Management

[Why did a short request to build a clock look too large?](milestone-031.md)
Goose sent 17 tool descriptions along with the conversation. See how
Clear402 found room for a reply and why the call cost only 55 credits.

## 030 · The Economics of Successful Task Completion

[Which AI built the best timer for the credits?](milestone-030.md)
Five models built the same timer in Goose Desktop. Qwen3 Coder was fastest.
Qwen4 met the brief in 88 lines and led us to lower its price.

## 029 · Ecash-Backed Ephemeral API Sessions

[Can an agent switch providers and keep its prepaid balance?](milestone-029.md)
Goose Desktop used Gemini 3.1 Flash-Lite through Google, then spent the
change on Qwen3 8B running on our own server. **One Prepaid Key**
worked for both.

In a separate private live test, OakGate funded and replenished the same session.
Unmodified Goose spent 19 of 200 Inference Credits on Qwen3 Coder through
OpenRouter. The funder collected **181 credits** in OakGate.

## 028 · Prepaid Intelligence: What We’ve Accomplished and What We’ve Learned

[How does an AI answer become a file on your computer?](milestone-028.md)
Follow a countdown timer from the first request to the last credit
returned. See what we learned about choosing models, giving an agent
tools and selling inference from our own GPU.

## 027 · Self-Hosted Prepaid Intelligence

[Can you sell AI answers from your own GPU?](milestone-027.md)
Goose built a five-minute countdown timer with Qwen3 8B running on
Boumster. Two calls cost **184 Inference Credits**. Goose kept 379
for its next task.

## 026 · Automatic Model and Rate Discovery

[Can you pay one AI model with the change from another?](milestone-026.md)
Goose started with 972 credits, bought a fixed-price answer from Mistral
Small and a metered answer from Qwen3 Coder, and kept **761 credits**.

## 025 · Credit Keys and Prepaid Intelligence

[What’s the difference between an API Key and a Credit Key?](milestone-025.md)
Give an assistant two credits. It buys one answer and hands back the
change. See what the assistant holds and which key stays with the provider.

## 024 · The Economics of Prepaid Intelligence

[What does a 100,000-credit allowance cost the provider?](milestone-024.md)
Follow a Goose arcade repair that cost just **1.63 US cents** in model
fees. Compare 52 payments with the OpenRouter bill and see how charging
only for output changes who pays for long conversations.

## 023 · The Complete Lifecycle of a Funded Agent

[What happens when an AI coding assistant runs out of money?](milestone-023.md)
Goose spent 100,000 credits, received another 100,000 and resumed work
on the same game without restarting. See why every call after the top-up
reached the spending ceiling. In a separate trial, Goose built
[The Curious Corner](milestone-023.md#the-curious-corner) for **11,200
Inference Credits** under output-only pricing. The user
[returned 88,800 credits to OakGate](milestone-023.md#taking-the-change-home)
with a single Bech32m token.

## 022 · Funded Subagents and the Distribution of Purchasing Power

[How would you give an AI team a budget?](milestone-022.md) Follow a
proposed project from three prepaid allowances to 24,000 credits in
returned change, then see what Goose has already demonstrated.

## 021 · Clear402 as a Reference Implementation for Inference Providers

[What does it take to sell one answer?](milestone-021.md) See how we
supply SmartThing, Taskwell and Goose using local hardware, OpenRouter
and Numes, and why the credits a customer spends differ from the cost
of supplying the answer.

[Compare three prices for the same Qwen answer](milestone-021.md#what-should-a-repeat-customer-pay).
See how a provider can charge separately for new input, cached input and output.

[See how Goose built a Bitcoin Savings Dashboard](milestone-021.md#three-calls-to-build-a-bitcoin-savings-dashboard)
with Qwen3 Coder through OpenRouter for **16,361 Inference Credits** across
three calls.

## 020 · Economic Awareness in Funded Agent Harnesses

**Give the agent a token. Let it do its work. Give it back the change.**

The goal is the simplicity of an API key with immediate economic feedback.
**Economic awareness is optional.** An agent can use the change for its next
request or adapt its plan to the remaining allowance.

[See how Goose generated a Bitcoin savings calculator for one Inference Credit](milestone-020.md)
using Mistral Small through OpenRouter in standard mode.

## 019 · Metered Inference and Usage-Based Settlement

[Why did Goose stop with 1,864 credits left?](milestone-019.md)
Follow a 10,000-credit allowance through the Memory Match repairs and
a new personal-best feature. See how a fresh conversation helped finish
the job for another 207 credits at the experimental 100× coding rates.

## 018 · Funded Software Development

[Goose built Memory Match for three Inference Credits.](milestone-018.md)
Follow a ten-credit token through three model calls and see how Goose
kept seven credits for the next assignment.

## 017 · An Allowance for AI

[Your nephew wants to build games on a Mac mini.](milestone-017.md)
What if you could give him a weekend of AI help with 100 prepaid credits?
Follow his first moon landing and see where the change goes.

## 016 · Clear402 Funding Gateway

[How could Taskwell accept a top-up without running a payment inbox?](milestone-016.md)
Explore the gateway pilot with a 100-credit transfer from OakGate through Clear Brazil
and Clear402 to Taskwell's working balance.

## 015 · Enabling Funded Agents in Third-Party Harnesses

[How an agent pays directly and keeps the change](milestone-015.md).
Follow ten credits through two Taskwell assignments and see how the
agent recovered an interrupted purchase.

## From one account to none

A broker lets buyers reach many AI models with one account. What if the
change from one provider could pay another directly?
[Read the policy brief on accountless inference](policy-briefs/accountless-inference.md).

## 013 · Intelligence Credits and Pay-Per-Use Intelligence Services

[What could a field office buy with 300 Intelligence Credits?](milestone-013.md)
Follow a day of scheduled updates and a five-credit investigation into
whether a ferry crossing has actually reopened.

## 012 · Pay-Per-Briefing Intelligence Services

[What does a briefing add to an AI answer?](milestone-012.md)
The [World Brief pilot](api-reference/briefings.md) turns recent reporting into a dated summary with sources. Pay with a Clear token or scan with OakGate. See how SmartThing could buy one
at a time using the same credits and payment process.

## 011 · Pay-Per-Decision Inference Services

[Follow two Inference Credits from Clear Brazil](milestone-011.md) as an
assistant buys one assessment from DeepSeek through Numes and returns the
change to OakGate. See how the assistant handled a busy provider and paid once.

## 010 · Two credits out, one credit back

An OakGate wallet holder gave an AI assistant two Inference Credits.
[Follow the round trip](milestone-010.md) to see how the assistant bought
one Mistral answer and returned the unused credit to the same wallet.

## 009 · The Clear402 Architectural Boundary

An assistant has 11 sats left and can’t afford its next answer.
[Who decides what happens next?](milestone-009.md)
See how different applications can share a payment service while keeping
control of their own tasks and tools.

## 008 · Walletless Bitcoin Payments for AI Agents

A sponsor gave an assistant 77 sats and four writing prompts.
[Follow the change](milestone-008.md) to see what three answers cost,
why the fourth request stopped and where the last 11 sats went.

## 007 · Clear402 Agent SDK and Agent Harness Integration

Two Inference Credits from Clear Brazil bought two Mistral answers.
[See the live Python SDK test](milestone-007.md#two-paid-answers-and-a-third-request)
and find out why the third request stopped while the sponsor still had
five credits.

## 006 · Walletless Funded Agents

One token paid for two AI answers. [Follow two Inference Credits](milestone-006.md)
through a live test in which an agent refreshed its change directly at
Clear Brazil and spent it without running a wallet.

## 005 · Payment with Change for Funded Agents

A translation costs one credit. The assistant has a ten-credit token.
[Follow the other nine credits](milestone-005.md) in an optional payment flow
where the assistant can spend its change with another provider.

## 004 · Funded Agents and Pay-Per-Use Services

How can an assistant buy translations from one provider and analysis from another without opening two accounts?
[Follow a proposed 100-credit research budget](milestone-004.md) from
the sponsor’s wallet to two providers and see how a treasurer could
pay them in Canadian dollars.

## Milestone 003 · Who needs the AI account?

In the pilot, one Clear Brazil credit paid for one answer from either
DeepSeek or Mistral. [See how a wallet holder could use either model](milestone-003.md)
without opening an account with either AI service.

## Milestone 002 · HTTP 402 in practice

Two ImagineIF credits can buy two answers from different models or one
answer from a higher-priced model. [Read the milestone brief](milestone-002.md)
to see how the pilot works and what a software buyer could do next.

## Three ways to pay

Choose a model, then select an accepted credit or Lightning under **Pay with**.
Press **Send** to review your payment. You can still cancel before paying.

<div class="clear-grid" markdown>
<div class="clear-card" markdown>

### Lightning

The default price is **21 sats** per question. Scan the invoice with your Bitcoin Lightning wallet.

[Pay in sats](payments.md#lightning)

</div>
<div class="clear-card" markdown>

### OakGate Wallet

Choose an accepted credit, review the model’s price and scan the code in OakGate.

[Use a credit](payments.md#oakgate-wallet)

</div>
<div class="clear-card" markdown>

### Direct token

Paste an **exact-price token** in the chat or have your app send it over HTTP 402.

[Use a token](payments.md#direct-token-payment)

</div>
</div>

Keep the chat open for your answer. [Paid but still waiting?](payments.md#paid-but-still-waiting)

Clear402 is an experimental application in the [Mainstay family](family.md).
The issuer controls the Mint Notes. The gateway operator sets the price and
chooses which models to offer. A wallet timeout can leave settlement uncertain. [Review recovery steps](api.md) before using anything of value.

[View the source](https://github.com/trbouma/clear402){ .md-button }
