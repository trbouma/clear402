# 005 · Payment with Change for Funded Agents

**Design brief · Opt-in implementation · 21 December 2026**

[Visitor overview](../website/milestone-005.md) · [004 · Funded Agents](004-funded-agents.md) · [Current HTTP API](../website/api.md)

A research agent can afford a one-credit answer but holds a Cashu token
worth ten. Could the agent pay with that token, receive nine credits back
and take them to another provider? Clear402 now offers that option on
its OpenAI-compatible chat endpoint.

**Exact payment remains the default.** The operator enables specific named
routes and sets tender limits. The agent explicitly requests change for one
purchase. [Read the configuration and client contract](../website/api.md#payment-with-change).

[006 · Walletless Funded Agents](006-walletless-funded-agents.md) documents a live client that refreshed its change at Clear Brazil and spent the replacement on a second answer.

## When change helps

| Method | What the agent gives the provider | Where the remaining budget sits |
| --- | --- | --- |
| Exact payment | One credit after the wallet prepares an exact token | Nine credits stay with the agent |
| Prepaid pack | Ten credits for ten requests on one route | Nine requests remain on that route after the first answer |
| Payment with change | A ten-credit token for a one-credit request | The agent receives a new nine-credit token |

Prefer exact payment when the wallet can prepare it. Change is useful for
an agent handed a pre-funded token that cannot make an exact payment on
its own. The trade-off is real. The gateway temporarily controls all ten
credits and can see the returned bearer proofs. The agent must trust it
to return the difference and should refresh the change promptly.

## Example exchange

Use the existing `inference-mistral` offer as an example. The agent checks
the price, model, mint, canonical unit and full keyset against its policy.
The quote remains **one** Inference Credit from Clear Brazil, even when
the agent tenders ten. The initial pilot assumes zero swap fees.

1. The gateway advertises change support and a maximum tender per offer
   in its terms. An absent capability means exact payment only. The agent
   caps both the purchase price and the amount it will hand over.
2. The agent saves the exact request, original token and a fresh random
   256-bit retry key in protected storage before sending. It explicitly
   requests change and binds the expected price and offer to the request.
   Require an explicit private `Idempotency-Key` for change. The existing
   token-derived fallback alone is insufficient for recovering bearer value.
3. Clear402 checks the request against the selected route before inference.
   Reject stale terms, underpayment, excessive tender, mixed identities,
   duplicate proofs and unsupported fees. Keep exact payment as the default.
4. After successful inference, durably save the answer and payment intent.
   Ask Safebox-Acorn to swap the tender into disjoint outputs for the
   provider and agent. Only the provider’s share enters its spendable
   balance. Wait for confirmed settlement and recoverable change before
   returning the answer, even when ordinary chat permits early replies.
5. The agent validates the returned token, refreshes it into its wallet
   once and reconciles the purchase. It can then use the credits with
   another provider accepting the same mint, unit and keyset.

Illustrative response from `POST /v1/chat/completions?route=inference-mistral`,
with a shortened answer and a non-spendable placeholder for the token.

```json
{
  "id": "chatcmpl-example",
  "object": "chat.completion",
  "created": 1797897600,
  "model": "openrouter://mistralai/mistral-small-3.2-24b-instruct",
  "choices": [
    {
      "index": 0,
      "message": {"role": "assistant", "content": "The report covers three regions."},
      "finish_reason": "stop"
    }
  ],
  "settlement": "settled",
  "payment": {
    "mint": "https://brazil-mint.safebox.dev",
    "unit": "cmu-008057f10479383f",
    "keyset": "01cce3f368fe30d2557424c024ad6f6d5320f7934129c7d6b914fd9e2e5e3354e7",
    "received": 10,
    "charged": 1,
    "change": 9,
    "change_token": "cashuB...example"
  }
}
```

The optional `payment` object belongs to the wallet integration. Keep it
out of model context, conversation history, telemetry and logs. A client
that only reads `choices` or discards extra response fields must use exact
payment. A wallet must verify the actual proofs against the quoted full
keyset and amount before counting the change as spendable.

## Recovery is part of payment

The invariant for the fee-free pilot is **received = charged + change**.
For this example the gateway records ten tendered, one earned and nine
returned. Returning change creates no new issuance.

| Interruption | Required outcome |
| --- | --- |
| Model fails before the swap | Leave the token unconsumed by Clear402. |
| Mint outcome is uncertain | Keep the operation pending. Recover the original outputs from the journal before retrying any transfer. |
| Gateway restarts after the swap | Reconcile the original swap and saved answer without running inference or paying change again. |
| Agent misses the response | Replay the same answer and same change token for the authenticated retry. |
| Agent crashes during import | Resume its wallet journal and count the change once, even if the old token is now spent. |

Bind recovery to the original payment, private retry key, model, offer,
quoted price, change mode, message and history. Check for a matching
completed operation before checking whether inputs are spent. Reject a
conflicting retry or a concurrent attempt to reuse the proofs. Never expose
change through a public purchase ID, receipt lookup or settlement ticket.

Keep recoverable bearer data encrypted at rest and send it only over HTTPS
with `Cache-Control: no-store`. Define the recovery window, acknowledgement,
retention and unresolved-claim procedure before accepting live funds.
A timeout must never trigger a fresh purchase automatically.

## Responsibilities and pilot gates

- **Clear Mint** validates inputs and signs replacement outputs. Prove the
  existing swap and recovery interfaces suffice using a disposable mint.
- **Safebox-Acorn** provides a recoverable split that journals both output sets
  before swap submission and can reconstruct them after a crash. Accepting
  the entire payment and separately exporting change leaves a failure gap.
- **Clear402** advertises the offer, enforces limits, binds retries and
  coordinates the saved answer with the wallet journal. Preserve the
  current exact-price checks for all existing paths.
- **Agent wallet** limits exposure, stores recovery material and imports
  each return once. Protect the token from the language model itself.

Start disabled. Exercise the ten-credit example in isolation, inject each
failure above and retry concurrently. Confirm one model execution on a
completed replay, one credit earned, nine spendable by the agent and zero
increase in outstanding issuance. Spend some change with a second test
provider and reconcile both wallets. Regression-test exact payments,
prepaid chat, QR, Lightning and existing early replies before any rollout.

## Isolated rehearsal

The OpenAI Python client paid ten disposable credits for one answer.
A temporary Clear ledger committed the swap before the test interrupted
its HTTP reply. After a gateway restart, Acorn restored the original split
and the agent imported nine credits. A second restart returned identical
change after import. The test observed one simulated model call, one
provider swap and one wallet import. Final balances were one and nine.
This exercise used a local relay substitute and no live customer funds.
