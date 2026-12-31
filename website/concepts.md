---
title: Concepts and Terminology
description: Choose between a transferable Credit Key and a Prepaid Key, and learn when to use a Recovery Key.
---

# Clear402 Concepts and Terminology

**Who should be able to take the money elsewhere?** Give someone a **Credit Key** if they should control the value. Give an assistant a **Prepaid Key** if it should only buy services. Keep the **Recovery Key** with the person responsible for the funds.

## Three keys, three jobs

| Key | What it gives the holder | What happens to the change |
| --- | --- | --- |
| **Credit Key** | Transferable value. Spend it directly on a compatible offer, give it to someone else or deposit it into a session. | On a direct purchase with change, save the replacement Credit Key. The original proofs have been spent. |
| **Prepaid Key** | Permission to buy eligible services using a funded balance. Paste this key into your app’s API key field. | Clear402 keeps the change in the session. The app keeps using the same key. |
| **Recovery Key** | Authority to reconcile an interrupted purchase, stop new spending and collect the remainder. | Closing returns any remaining value as a Credit Key once pending operations resolve. |

**Proof-Backed API Key (PBAK)** is the technical term for a **Prepaid Key**. Older versions of Clear402 called it a *Session API Key*. Your existing key still works. A conventional API key often authorizes usage against a provider account. A Clear402 Prepaid Key authorizes spending against digital notes that Clear402 holds for one session. The operator keeps any upstream provider API key private.

## Sharing a key and delegating an allowance

Today, two people with copies of the same Prepaid Key can spend from the same balance. [Delegated Prepaid Keys](milestone-035.md) are a proposal to give each worker a separate allowance. A worker could return unused credits to its parent. Only the root Recovery Key holder could withdraw the family’s remaining credits.

## Follow 200 credits through Goose

In a [live test with unmodified Goose](milestone-029.md), the funder paid 100 Inference Credits from OakGate by QR. Goose used a Prepaid Key and spent 12 credits. The funder added another 100, bringing the available balance to 188. Goose spent 7 more with the same key. The funder used the Recovery Key to close the session and collected **181 credits** in OakGate.

A payment-aware client can instead [pay with a Credit Key](milestone-025.md). In that case the client must save the change itself. The earlier modified Goose client did exactly that. Both approaches remain useful.

## What backs an Inference Session?

[Manage proofs, not accounts](milestone-035.md#manage-proofs-not-accounts) means each session’s purchasing power comes from the specific unspent notes Clear402 holds for it. The balance is a summary. Under the delegation proposal, every child would need its own separate notes before it could spend.

A **Cashu proof** is a digital note issued by a mint. A **Credit Key** packages proofs into a transferable Cashu token. The supported `cashuB` and `cashub1` encodings can represent the same proofs. Converting between them creates no additional value.

An **Inference Session** holds a dedicated set of proofs with one **credit identity**. Clear402 matches the mint, unit and keyset. A matching display name alone is insufficient. A supported credit can fund a session even when no compatible model is available.

- **Funding** exchanges a deposited Credit Key for fresh proofs. The old copy cannot restore the deposit. A QR payment is another way to fund the session.
- **Available** means value ready to spend. **Reserved** means value held while a purchase or top-up is pending. A reservation can cover the whole balance even for a small purchase.
- **Settlement** confirms the amount charged and the remaining change. Check the outcome of a pending purchase before trying again.
- **Depleted** means the session has run out of funds. Either the Prepaid Key or the Recovery Key can inspect the balance and, where enabled, start a same-credit top-up. Someone still has to supply the funds.
- **Closed** means the Prepaid Key can no longer spend. Collect any refund once. Repeating the close request returns the same refund.

You can switch among eligible models at one gateway. To move funds to another operator, recover the remaining Credit Key and check that the other operator accepts its credit identity.

## What counts toward the price?

**Prepaid Intelligence** is the service you buy with credits. A **credit** is a whole unit of purchasing power. **Inference Credits** are one particular credit accepted by Clear402. Other credits can buy different amounts of the same service.

A **rate sheet** sets the price for a service and credit identity. A fixed offer charges for a defined result. A metered offer counts published units of usage, rounds the charge to whole credits and applies the offer’s ceiling.

| Unit | What Clear402 measures |
| --- | --- |
| Inference tokens | Pieces of model input and output. A provider can price cached input separately from the rest of the input. |
| SVG tokens | Pieces of the delivered vector file’s text, counted with the specified tokenizer. [See a real design receipt](milestone-032.md#how-clear402-calculated-the-charge). |
| Inference Credits | What the customer pays after the rate and any ceiling are applied. |

A **Funded Agent** is software given an allowance to buy services. A **Funded Thing** is a device with that capability. Either can hold a Credit Key directly or use a Prepaid Key.

## What to keep private

Treat all three keys as secrets. A copied Credit Key can be spent by whoever uses it first. A copied Prepaid Key can exhaust the allowance, including future top-ups. A copied Recovery Key can withdraw what remains. Keep the Recovery Key separate from the assistant and its tools.

Clear402 holds the session proofs. Recovery depends on the operator preserving them and the mint accepting them. The Recovery Key cannot recreate lost proofs or reverse completed purchases.

An **idempotency key** identifies one purchase for retries. It grants no independent spending or withdrawal authority. Keep it with the original request and reuse it only for that operation.

[Choose an API access method](api-reference/overview.md){ .md-button }
[How proof-backed access works](milestone-034.md){ .md-button }
