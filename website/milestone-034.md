---
title: Proof-Backed API Keys (PBAK)
description: Learn which key to give an AI assistant, which one to keep and how a funder collected 181 unused credits from Goose.
---

# 034 — Proof-Backed API Keys (PBAK)

**Which key should you give an AI assistant?** If you want it to buy answers while you keep control of any money left over, give it the **Prepaid Key**. Keep the **Recovery Key** yourself.

Paste your Prepaid Key into the app’s **API key** field. The technical term is **Proof-Backed API Key (PBAK)** because Clear402 holds digital notes for that session.

[Explore the full Clear402 vocabulary](concepts.md)

## Three keys at a glance

| Key | What it lets you do | Who should hold it? |
| --- | --- | --- |
| **Credit Key** | Spend, transfer or deposit a specific amount of digital cash. | Whoever should control that value. |
| **Prepaid Key** | Buy eligible services from the funded balance. | The app, agent or device doing the work. |
| **Recovery Key** | Resolve a pending purchase, close the session and collect what’s left. | The person or organization responsible for the funds. |

A **Credit Key** works like cash. Someone who gets a copy can spend it before you do. If you use it to fund a session, Clear402 exchanges it for fresh digital cash. Saving a copy of the original won’t recover your deposit.

## What happened to 200 credits?

We gave an unmodified copy of Goose a Clear402 Prepaid Key and asked it two arithmetic questions. Goose used Qwen3 Coder through OpenRouter. Each question triggered two paid calls.

| What happened | Available in the session |
| --- | ---: |
| We funded the session from OakGate | 100 |
| Goose answered the first question for 12 credits | 88 |
| We added another 100 credits | 188 |
| Goose answered the second question for 7 credits | 181 |
| We closed the session and collected 181 credits in OakGate | 0 |

**Goose spent 19 credits. We got 181 back.** Goose kept the same Prepaid Key through the top-up. Only the funder held the key needed to withdraw the remainder.

[See the live top-up and recovery test](milestone-029.md)

## What makes the key proof-backed?

Think of a session as an envelope that Clear402 holds for you. Inside are digital notes called **Cashu proofs**. Their amounts determine how much value the session holds. When you buy an answer, Clear402 takes payment and puts the change back in the envelope. Your app keeps using the same key.

You may briefly see credits marked **reserved** while a payment settles. The amount reserved can be larger than the final charge. Check the settled receipt before deciding how much you spent.

## Can I use the credits elsewhere?

You can switch among compatible models at the same Clear402 service with your Prepaid Key. Each model can charge a different rate. A session holds one kind of credit, so top-ups must match it.

To move the remainder to a different operator, close the session with your Recovery Key. Collect the returned Credit Key and use it wherever that credit is accepted. Closing permanently disables the old Prepaid Key.

## What if someone copies a key?

A copied Prepaid Key can use up the entire allowance, including future top-ups. If it leaks, close the session before adding more funds. Keep the Recovery Key separate from the assistant and out of chat. Anyone who holds it can claim unused funds.

Clear402 holds the digital notes while the session is open. Recovery depends on the operator keeping those notes and the session records available. The Recovery Key alone cannot restore them if they are lost.

[How Credit Keys work](milestone-025.md){ .md-button }
[Read the 034 architecture brief](https://github.com/trbouma/clear402/blob/main/docs/034-proof-backed-api-keys.md){ .md-button }
