# 006 · Walletless Funded Agents

**Design brief · Proposed client workflow · 21 December 2026**

[Visitor overview](../website/milestone-006.md) · [005 · Payment with Change](005-payment-with-change.md) · [API contract](../website/api.md#payment-with-change)

**Give an agent a budget. All it needs is a token.**

A sponsor gives an agent one Clear bearer token. Each time the agent buys
a service for less than the token’s value, it saves the returned change
token as its next payment. The agent can stop after any purchase and keep
the unspent value outside the provider’s account system.

## What the live test established

On 21 December 2026, a dedicated Acorn on Spurline received ten Inference
Credits issued by Clear Brazil. The agent submitted all ten to Clear402’s
`inference-mistral` route for one Mistral Small 3.2 answer. Clear402
charged one and returned a nine-credit `cashuB` token. The agent imported
it into Acorn. A fresh wallet session read nine credits, and Clear Brazil
reported both replacement proofs unspent.

**The proposed experiment changes the last step.** Keep the returned
token and present it directly with the next request. The live test verified
wallet import. It did not exercise consecutive walletless purchases.
An earlier isolated Acorn rehearsal spent change with a second receiver.

## Where the wallet work goes

| Participant | Responsibility |
| --- | --- |
| Sponsor | Export a token within the agent’s spending limits, deliver it privately and stop treating those proofs as available. |
| Agent’s payment client | Check the offer, protect the token, serialize purchases and persist the next token or a pending retry. |
| Clear402 provider | Price the service, use its receiving Acorn to settle, and return recoverable change with the answer. |
| Clear mint | Check the inputs, prevent a second spend and sign replacement proofs. |

With direct reuse, the agent can operate with an HTTPS client and durable secret storage.
It needs no Acorn instance, Nostr identity, relay subscription, direct
mint connection or customer API key. The sponsor and provider still
need payment infrastructure. A small client can decode Cashu tokens
locally to check their contents. Decoding alone cannot prove spendability.

## One token, one purchase at a time

Use the existing [Chat Completions extension](../website/api.md#payment-with-change).
The sponsor supplies the expected mint, CMU, full keyset, face value,
trusted gateway origins and spending limits independently of the token.
For each question, read the offer and compare the HTTP 402 challenge with
those expectations. Check the model, price and total tender limit.

| Current token | Client action |
| --- | --- |
| Worth less than the price | Stop, select a cheaper compatible offer or ask the sponsor for funds. |
| Worth exactly the price | Send an ordinary exact payment. Omit `X-Clear402-Change`. Expect no change token. |
| Worth more than the price | Require advertised change support and a value within both tender caps. Send the quoted `X-Clear402-Change` value. |
| Too large or unsupported | Keep the token. Ask the sponsor to split it or choose another trusted offer. |

A 100-credit token cannot pay a route capped at ten, even for a
one-credit answer. The agent cannot split the token locally by editing
its amount. Switching providers also requires a compatible mint, unit,
keyset, price and change policy.

## Durable client state

1. **Ready.** Lock the current token for one purchase. Generate a fresh
   private retry key with `secrets.token_hex(32)`. Before sending, save
   the token, key, trusted endpoint, offer, headers and exact message
   body in an encrypted pending record. Only the payment client sees
   bearer material. Disable redirects and automatic credential logging.
2. **Pending.** Send the token once through either the Bearer or
   `X-Cashu` header, plus `Idempotency-Key`. Keep the original token
   unavailable for other work. After a timeout or HTTP 503, retry the
   identical purchase. Never switch providers or generate a new key
   while its outcome is uncertain.
3. **Paid with change.** Require confirmed settlement. Check that
   `payment.received` equals the value tendered, `payment.charged`
   equals the agreed price and the difference equals `payment.change`.
   Check the returned token’s mint, unit, full keyset and proof total.
   Atomically save the answer and replace the pending record with
   `payment.change_token`. A late duplicate response must never
   overwrite a newer token. Pass only the answer to the language model.
4. **Exact final payment.** If an early reply includes a pending ticket,
   retain it and follow [settlement status](../website/api.md#retries-and-settlement).
   Mark the budget exhausted only after confirmed payment. Never read
   `payment.change_token` on an exact response.

Missing change on an overpayment, a conflicting retry, changed terms or
an inconsistent response requires reconciliation. Preserve the pending
record and stop spending. A lost token without recovery material can
mean permanent loss. Restoring a stale backup can resurrect a spent token.

## Trust and exposure

Anyone holding a copy can attempt to spend it. That includes the sponsor
who supplied the first token and the provider that generated the change.
A provider could spend a retained copy before the next purchase.
The amount exposed is the **whole tender**, even when the price is small.
A stable sequence of retries or reused change can also link purchases.

### Four ways to handle the nine credits

| Choice | Who could spend a retained copy after success? | Client responsibilities |
| --- | --- | --- |
| Reuse the returned token | Clear402’s payment service could still spend its copy. | Store the change and serialize purchases. No direct mint call. |
| Ask Clear to refresh it (proposed) | The old copy is spent. The mint sees the replacement and could retain it. | Contact the pinned mint, protect a separate recovery secret and save the fresh token. |
| Use a local helper (proposed) | The payment service loses access and the mint signs blinded outputs without seeing the fresh spending secrets. | Generate and unblind locally, retain recovery state and use the existing mint swap API. |
| Import into a wallet and swap | Same protection as a local swap. The wallet controls the refreshed proofs. | Let the wallet manage proof selection, recovery and future payments. This was the live test path. |

The relevant party is the gateway that made change. An upstream model
provider need never see the token. All four choices still rely on the
mint to enforce its ledger. A successful refresh invalidates old copies.
It cannot prevent the gateway from withholding change or spending it
first. Use small tenders and trusted gateways even with a wallet.

### When to refresh

A sponsor can require a refresh on receipt of the starting budget, after
each purchase, before changing providers, at session end or above a value
threshold. Waiting leaves a longer opportunity for a copied token to be
spent. Never silently downgrade from local blinding to mint assistance.

Finish purchase recovery first. For a refresh, lock the returned change
in a separate pending operation before contacting the mint. Use a fresh
private retry secret for mint assistance or save the local output secrets
and blinding data for a client swap. Recover that same operation after a
timeout. Check the mint, CMU, full keyset and unchanged value before
atomically replacing the token. Never forward the original while a swap
is pending. Exact payment leaves nothing to refresh.

See Clear’s [Mint-Assisted Token Refresh proposal](https://github.com/trbouma/clear/blob/main/docs/MINT-ASSISTED-TOKEN-REFRESH.md).
This optional step is independent of the Clear402 payment API.

## Proposed acceptance test for direct reuse

Use a fresh three-credit token and a one-credit route. Buy three answers
with successive tenders of three, two and one. Interrupt delivery of the
first response, restart the client and recover the identical change.
Race two tasks for the second purchase and verify that only one proceeds.
Pay exactly on the third request, then attempt a fourth with no funds.

Success means three settled purchases, three credits earned, zero
remaining and no fourth paid request. Confirm independently that the
agent made no wallet, relay or mint calls and that no token entered the
model context, logs or visible transcript.
