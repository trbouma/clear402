---
title: Delegated Prepaid Keys and Hierarchical Purchasing Power
description: See how an AI assistant could give other agents a spending allowance while you keep the only key that can withdraw unused credits.
---

# 035 — Delegated Prepaid Keys and Hierarchical Purchasing Power

**Could your AI assistant hire help without giving anyone the ability to cash out?** Imagine asking it to prepare a report. It can give a researcher and a writer their own budgets. You keep the only key that can withdraw what’s left.

This is a **proposed feature**. Clear402 already separates spending from withdrawal for [one funded session](milestone-034.md). Delegating part of that balance to another Prepaid Key is the next step we’re exploring.

## What changes when I delegate?

Imagine you have 10,000 credits.

| What you do | What happens |
| --- | --- |
| Share a copy of your Prepaid Key | Either holder can spend all 10,000. You share one balance. |
| Delegate 3,000 to a new Prepaid Key | Your assistant can spend 3,000. You have 7,000 available and can recall what the assistant leaves unspent. |
| Withdraw with your Recovery Key | Spending stops across the family. Once payments settle, you receive the unused credits as a transferable Credit Key. |

**Keep the Recovery Key private.** Anyone with a copy could claim the remaining funds. A worker can also share its own Prepaid Key, but each copy draws from the same allowance.

## Manage proofs, not accounts

Where do those 3,000 credits come from? Clear402 holds digital notes called **Cashu proofs**. It would set aside notes worth 3,000 for your assistant and keep separate notes worth 7,000 for you. If the notes don’t divide evenly, Clear402 would ask the mint to make change before the assistant could spend.

The assistant would need only its Prepaid Key. It could start work without opening a customer account. When you recall the allowance, the unused notes would go back to your session.

**What if the displayed balances disappeared?** Clear402 should be able to rebuild them from the notes it holds and the records of payments still in progress. Changing a number on screen could never create more credits.

## Can my assistant send credits to another key?

**Your assistant can give a worker a new Prepaid Key. It cannot send credits from its allowance to a key the worker already has.** The new key stays under your original Recovery Key. If the worker returns unused credits, they go straight back to the parent.

To move those funds to an independent session, you would use your **Recovery Key** to close the hierarchy and collect the unspent balance as a **Credit Key**. You could then use that Credit Key to top up another compatible Prepaid Key.

## How far can 100,000 credits go?

You give your assistant a **Prepaid Key** funded with 100,000 Inference Credits and keep the **Recovery Key**. Your assistant sets aside 30,000 for research and 20,000 for writing. With your permission to delegate further, the researcher gives a fact-checker 10,000 from the research budget.

| Who can spend now? | Available credits |
| --- | ---: |
| Your assistant | 50,000 |
| Researcher | 20,000 |
| Fact-checker | 10,000 |
| Writer | 20,000 |
| **Total** | **100,000** |

Each worker gets a separate Prepaid Key. The fact-checker can spend up to 10,000 on eligible services. Even if someone copies that key, they cannot spend the writer’s credits or withdraw the allowance into a wallet.

## What happens when a worker finishes?

Suppose the researcher spends 6,000 credits and the fact-checker spends 3,000. Your assistant can **recall** the research work, including the fact-checker’s allowance. Once pending payments settle, the unused **21,000 credits** go back to your assistant. The writer can keep working. To reassign the returned credits, your assistant would create a fresh Prepaid Key for the next worker.

A worker can also **return** an allowance voluntarily. Either way, the credits go back to the agent that provided them. The worker cannot choose a different destination.

## Why keep just one Recovery Key?

If the assistant received a new Recovery Key every time it assigned work, it could give its entire balance to a new worker and immediately cash it out. That’s why delegation would produce only a Prepaid Key.

Your original Recovery Key would let you stop the whole team, even if a worker disappeared. After outstanding charges settle, you could collect the remaining balance as a transferable **Credit Key**. If the writer spent another 4,000 and your assistant spent nothing else, you would get **87,000 credits back**.

[Which key does what?](concepts.md){ .md-button }
[Read the 035 architecture brief](https://github.com/trbouma/clear402/blob/main/docs/035-delegated-prepaid-keys-and-hierarchical-purchasing-power.md){ .md-button }
