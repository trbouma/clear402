# 010 · The OakGate to Clear402 Funded Agent Round Trip

**Live test passed · 21 December 2026 (Toronto)**

[Visitor overview](../website/milestone-010.md) · [Chat Completions API](../website/api-reference/chat-completions.md) · [Python Agent SDK](../sdk/README.md)

An OakGate wallet holder issued a two-credit Cashu token, funded a Python
client for one Mistral request and redeemed the one-credit change in the
same wallet. The original token matched the Clear402 purchase. The token
released by the SDK matched the completed OakGate import.

[Milestone 007](007-clear402-agent-sdk-and-agent-harness-integration.md)
showed an agent spending its change on a second answer. This test stopped
after one purchase and returned the unused budget to the sponsor.

## Live configuration

| Component | Role in the test |
| --- | --- |
| [OakGate 9026b35](https://github.com/trbouma/oakgate/commit/9026b359052c78d704b1d06746cd929e4acf2c87) | Issued a token from an existing balance, then accepted the change through Scan |
| Clear Brazil | Issuing mint at `https://brazil-mint.safebox.dev`, Inference Credits (`cmu-008057f10479383f`) |
| Python Agent SDK | Encrypted local budget, two-credit maximum tender, direct change |
| [Clear402 cdb2c31](https://github.com/trbouma/clear402/commit/cdb2c31daa7fbfdad54fd0b9152ca9bd4369f319) | Gateway at `https://compute.safebox.dev`, route `inference-mistral` |
| Model | `openrouter://mistralai/mistral-small-3.2-24b-instruct` at one credit per answer |

## The purchase

1. **Fund.** In OakGate, the sponsor chose **Send payment → Issue token**,
   selected Inference Credits and confirmed a face value of two. Tapping the
   QR code copied the raw `cashuB` token. The SDK checked the asset and
   amount before loading the token into its encrypted budget.
2. **Quote.** The client checked `GET /api/terms?route=inference-mistral`
   and the unpaid HTTP 402 challenge from
   `POST /v1/chat/completions?route=inference-mistral`. It verified the
   model, mint, unit, full keyset and price. The gateway allowed up to ten
   credits in one tender. The client limited this purchase to two.
3. **Pay.** The client saved the purchase for recovery and submitted the
   same question with the token, change quote and private idempotency key.
   The question was “In one short sentence, what is a funded AI agent?”
   Clear402 returned one answer and a new one-credit token with
   `settlement` set to `settled`.
4. **Return.** The client verified the change and used
   `EncryptedStore.release()` to move it out of the spendable budget.
   The sponsor used **Scan → Paste from clipboard → Review Code → Accept**
   in OakGate. Acorn staged and redeemed the Clear receipt. The client
   did not perform an intermediate mint-assisted refresh.

## Reconciliation

| Movement | Sponsor wallet change | Agent budget after step | Clear402 collected to date |
| --- | ---: | ---: | ---: |
| Issue and hand over the token | −2 | 2 | 0 |
| Buy one answer and receive change | 0 | 1 | 1 |
| Release and redeem change | +1 | 0 | 1 |

All amounts are Inference Credits. **Two tendered = one charged + zero
fees + one returned.** The net cost to the sponsor was one credit.

The read-only checks on Beelink and the local SDK store established the
following without publishing bearer material.

- **Issuance.** The OakGate payment was marked `sent`. The issued token
  matched the SDK completion ID derived from it and the payment digest
  recorded by Clear402.
- **Settlement.** One purchase matched the model dispatch, accepted receipt,
  mint, unit, keyset, price and saved SDK answer. No answer remained pending
  for that purchase.
- **Redemption.** The released change token matched the completed Scan
  ticket in the same OakGate wallet, for the same mint and unit. The SDK
  had no pending purchase and zero spendable credits after release.

## What the test establishes

The sponsor controlled the amount exposed to the client. The client needed
neither OakGate credentials nor an OpenRouter account. Clear402 maintained
the provider relationship. The sponsor performed both wallet actions
manually. The test covered one Clear offer, with no automatic return,
recurring access to the wallet or unattended agent workflow.

A bearer token can be spent by anyone holding a copy. Releasing change
removes it from the SDK's available budget. Only wallet redemption confirms
the return. Keep tokens out of prompts, logs and screenshots. If a response
is lost, resume the original purchase with its saved state. Reuse the same
release ID to recover an interrupted handoff and check the wallet before
attempting another import.

[Payment recovery](../website/api.md#payment-with-change) · [Architectural boundary](009-funded-agent-harness-integration-and-autonomous-task-execution.md)
