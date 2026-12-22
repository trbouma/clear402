# 006 · Walletless Funded Agents

**Milestone · Live test completed · 21 December 2026**

[Visitor overview](../website/milestone-006.md) · [005 · Payment with Change](005-payment-with-change.md) · [API contract](../website/api.md#payment-with-change)

**Give an agent a budget. All it needs is a token.**

An agent bought two distinct Mistral Small 3.2 answers with one token
worth **two Inference Credits**. Between purchases it exchanged the change
directly at Clear Brazil. Both purchases settled. The agent finished
with zero credits and the sponsor retained seven.

## Live test on 21 December 2026

The sponsor started with nine Inference Credits in a standalone Acorn on
Spurline. Acorn exported a two-credit `cashuB` token at zero fee. The
purchasing process used HTTPS, local token decoding and encrypted storage.
It never loaded Acorn, accessed the sponsor’s signing key, connected to a
relay or supplied a customer API key.

| Step | Operation | Agent budget |
| --- | --- | ---: |
| Fund | The sponsor supplied one two-credit token. | 2 |
| First answer | Clear402 accepted 2, charged 1 and returned a one-credit change token. | 1 |
| Mint-Assisted Token Refresh | Clear Brazil spent the change proof and returned a different proof worth 1. The fee was zero. | 1 |
| Second answer | Clear402 accepted the replacement as exact payment. Settlement completed with no change. | 0 |

### What we verified

- The live HTTP 402 offer at `compute.safebox.dev` priced each answer at
  one credit on `/v1/chat/completions?route=inference-mistral`. The route
  specified `openrouter://mistralai/mistral-small-3.2-24b-instruct`.
- The first request included the quoted `X-Clear402-Change` header. The
  client checked the settled payment amounts and sent the exact returned
  `payment.change_token` to Clear Brazil’s `POST /v1/token/refresh`.
- The replacement retained mint `https://brazil-mint.safebox.dev`, unit
  `cmu-008057f10479383f`, full keyset ID and value. Its proof secret
  changed. The second request used that very token as the Bearer credential
  and omitted the change header. The client confirmed `settled` for both
  payments and verified that the two completion IDs differed.
- Afterward, Clear Brazil’s `/v1/checkstate` reported all three distinct
  proofs spent. A fresh Acorn session verified seven unspent credits.
  The nine starting credits reconcile to seven retained plus two paid.
  No change passed through the sponsor wallet between purchases.

The two-credit budget covered both questions. The client could not draw
on the other seven credits. The test used one gateway and one mint.
Switching providers and spending the original change without refreshing it remain separate
experiments.

### Earlier wallet-based test

An earlier purchase tendered ten credits and returned nine. Acorn imported
the change and verified the balance. Those nine funded the sponsor’s
starting balance above. The two runs demonstrate different ways to handle
change.

[007 · Clear402 Agent SDK and Agent Harness Integration](007-clear402-agent-sdk-and-agent-harness-integration.md)
proposes packaging the two-purchase workflow for reuse in agent software.

## Where the wallet work goes

| Participant | Responsibility |
| --- | --- |
| Sponsor | Export a token within the agent’s spending limits, deliver it privately and stop treating those proofs as available. |
| Agent’s payment client | Check the offer, protect the token, serialize purchases and persist the next token or a pending retry. |
| Clear402 provider | Price the service, use its receiving Acorn to settle, and return recoverable change with the answer. |
| Clear mint | Check the inputs, prevent a second spend and sign replacement proofs. |

Mint-assisted refresh adds a direct call to the issuing mint. A client
that spends the original change directly can skip that call. The sponsor and provider still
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

### Four ways to handle change

| Choice | Who could spend a retained copy after success? | Client responsibilities |
| --- | --- | --- |
| Reuse the returned token | Clear402’s payment service could still spend its copy. | Store the change and serialize purchases. No direct mint call. |
| Ask Clear to refresh it (live test) | The old copy is spent. The mint sees the replacement and could retain it. | Contact the pinned mint, protect a separate recovery secret and save the fresh token. |
| Use a local helper (proposed) | The payment service loses access and the mint signs blinded outputs without seeing the fresh spending secrets. | Generate and unblind locally, retain recovery state and use the existing mint swap API. |
| Import into a wallet and swap | Same protection as a local swap. The wallet controls the refreshed proofs. | Let the wallet manage proof selection, recovery and future payments. The earlier ten-credit test used this path. |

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

For the tested path, check `clear_token_refresh.mode` in the trusted
mint’s `/v1/info`. Only `on` accepts new exchanges. Send the change in
`{"token":"cashuB…"}` with a separate random 32-byte `Idempotency-Key`
encoded as lowercase hex. Save both privately before sending. If the
reply is lost, retry the identical refresh within the advertised recovery
window (24 hours in this test). This deadline applies to retrieving a
lost response. It does not set an expiry date on the replacement credits.

See Clear’s [Mint-Assisted Token Refresh contract](https://github.com/trbouma/clear/blob/main/docs/MINT-ASSISTED-TOKEN-REFRESH.md).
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
