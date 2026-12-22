# 008 · Walletless Bitcoin Payments for AI Agents

**Live test passed · 21 December 2026**

[Visitor overview](../website/milestone-008.md) · [Python SDK](../sdk/README.md#pay-in-cashu-sats) · [API contract](../website/api.md#cashu-sats-with-change)

A sponsor gave a Python agent one Cashu token worth **77 sats**. The agent
bought three Gemma 3 answers, paid three sats in mint fees and retained
11 sats. Its fourth call stopped locally before it sent a request.

[Milestone 007](007-clear402-agent-sdk-and-agent-harness-integration.md)
demonstrated this budget model with Clear Brazil Inference Credits. This
run used bitcoin-denominated Cashu proofs and accounted for a mint fee
on every purchase. The agent reused change directly.

## What ran

| Component | Live configuration |
| --- | --- |
| Client | [Clear402 Agent SDK 0.2.0](https://github.com/trbouma/clear402/tree/6084194/sdk), encrypted local budget, direct change |
| Gateway | Clear402 `6084194` on Beelink, `https://compute.safebox.dev` |
| Offer | `cash-gemma`, locally hosted `gemma3:1b`, 21 sats per answer |
| Mint | `https://mint.safebox.dev`, unit `sat`, input fee 100 parts per thousand per proof |
| Limits | 100 sats maximum tender, 1 sat maximum mint fee per purchase |
| Receiver | [Safebox-Acorn 8cb3a78](https://github.com/trbouma/safebox-acorn/blob/8cb3a78/docs/CASH-PAYMENT-WITH-CHANGE.md), separate encrypted Cash split journal |

The sponsor verified five unspent proofs worth 32, 32, 8, 4 and 1 sats.
Acorn exported that exact set without a mint swap or export fee. The
sponsor’s test wallet reloaded at zero. The SDK budget opened at 77 sats.
The earlier Lightning checkout was a separate purchase and is excluded
from these figures.

## Settlement record

| Request | Tender (sats) | Service (sats) | Mint (sats) | Change (sats) | Observed time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sunrise over a lake | 77 | 21 | 1 | 55 | 5.9 s |
| Rain haiku | 55 | 21 | 1 | 33 | 4.0 s |
| Wind in pine trees | 33 | 21 | 1 | 11 | 4.1 s |
| Snow | — | 0 | 0 | 11 retained | Blocked locally |

Each tender after the first was the preceding response’s change. The
starting budget reconciled exactly as **77 = 63 collected + 3 fees + 11
remaining**. Times include client checks, settlement and local replay.
These three observations are not a throughput benchmark.

## How the agent paid

1. The SDK fetched `GET /api/terms?route=cash-gemma` and checked the
   unpaid HTTP 402 challenge for `POST /v1/chat/completions?route=cash-gemma`.
   It checked the approved gateway, model, mint, unit, full keyset and price.
2. The challenge quoted the service price. The SDK calculated the fee
   separately as `(input_fee_ppk * proof_count + 999) // 1000`. For the
   first five proofs, rounding once gave one sat. The SDK checked both
   fee caps and required positive change.
3. The SDK saved the pending purchase and sent the token as a bearer
   credential with the change quote and a private idempotency key. The
   gateway used its own Acorn to swap the proofs, credit the service and
   return fresh change. Each answer waited for settlement.
4. The SDK verified the payment asset, fee, fresh proofs and
   `received = charged + fee + change` before replacing the token. After
   each purchase we reopened the encrypted store and repeated the same
   purchase ID and body. The SDK returned the cached answer each time.
5. With 11 sats left, the SDK raised `FundingRequired`. The remainder
   stayed in the agent budget. It was not transferred back to Acorn.

## Independent checks and limits

Beelink recorded three distinct payment events, three split journal entries,
63 sats in completed Gemma 3 receipts and zero pending sat answers. A
separate mint proof-state check confirmed all original inputs were spent
and all 11 sats of final change were unspent. The service remained healthy
and the nine existing browser offers were unchanged.

The purchasing process used the standalone SDK over HTTPS. It had no
customer account, provider API key, Acorn wallet, signing identity or relay
connection. The sponsor and receiver still used wallets. No Lightning
invoice or on-chain transaction was needed for these three payments.

Cashu tokens are bearer funds. The gateway sees the full tender and can
retain a copy of the change. The mint’s unspent response established its
state at verification time, not exclusive possession. A sponsor can release
idle change privately to a wallet for a fresh swap, which may incur a fee.
Protect the encrypted store and its key separately and keep both out of
model context.

The live run checked completed-step replay. A separate disposable rehearsal
interrupted a mint response and restarted both sides. See the
[Cashu integration tests](../tests/test_cash.py) and
[recovery guidance](../website/api.md#cashu-sats-with-change).
