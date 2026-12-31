# 034 — Proof-Backed API Keys (PBAK)

**Status** — Architectural terminology for the funded sessions implemented in [029](029-ecash-backed-ephemeral-api-sessions.md). The interface now calls the spending credential a **Prepaid Key**. Its former label was **Session API Key**. Existing clients, credentials and endpoints stay the same.

[Concepts and Terminology](../website/concepts.md) · [Visitor overview](../website/milestone-034.md) · [Credit Keys](025-credit-keys-and-prepaid-intelligence.md) · [Funded subagents](022-funded-subagents-and-the-distribution-of-purchasing-power.md)

## Decision

A **Proof-Backed API Key (PBAK)** authorizes a client to consume eligible services against a funded session. Clear402 holds a dedicated set of Cashu proofs for that session. The client can keep using one credential as the underlying proofs change with purchases and top-ups.

**Delegate consumption while retaining the authority to recover and transfer unused value.** A funder can give a device or an agent the spending credential and keep the Recovery Key separately. Giving the agent a Credit Key instead hands it transferable value.

“Ephemeral” describes how long a session lasts. “Proof-backed” describes what funds it. A session can span multiple assignments and top-ups. Depletion stops new purchases until replenishment. Closure permanently ends spending under that key.

## Three keys, three kinds of authority

| Instrument | What the holder can do | What changes after a purchase |
| --- | --- | --- |
| **Credit Key** | Present transferable Cashu proofs to an accepting service, fund a session or pass the value to someone else. | A settled direct payment spends the tendered proofs. Save any replacement Credit Key returned as change. |
| **Proof-Backed API Key** | Discover eligible models and purchase services from the issuing Clear402 operator. | The key stays the same. Clear402 retains any change as the session’s new proofs. |
| **Recovery Key** | Reconcile a pending purchase, close the session and collect remaining value as a Credit Key. | The funder retains authority over the remaining balance. The key cannot undo settled purchases or reconstruct a lost spending key. |

Both session credentials can inspect the balance. Where top-ups are enabled, either can initiate a top-up, which still requires a separate payment. A PBAK cannot withdraw the proofs. A Recovery Key cannot authorize inference. The public session identifier grants neither authority.

## Where the value lives

A conventional API key often identifies a customer account or project whose ledger records charges. That account can also have a prepaid limit. Clear402 derives session value from the proofs allocated to the session.

~~~text
Client holds PBAK ──────► Funded session ──────► Dedicated Cashu proofs
                               ▲                         │
Funder holds Recovery Key ─────┘                         │
                                                         ▼
                                       Settled payment + session change
~~~

Each session binds one credit identity (mint, unit and keyset). A top-up must match that identity. A supported credit can fund a session before a model accepts it. The same key can select compatible models across upstream providers through the issuing gateway. Moving value to an independent gateway requires recovering a Credit Key and funding a session there, subject to acceptance.

The encrypted session record holds the current token. Clear402 sums its proof amounts and tracks reservations separately. It does not maintain a second authoritative monetary balance. A balance read reports the stored state, not a fresh mint attestation. An operation can reserve the full token even when the approved charge is smaller. Reserved value is unavailable for concurrent spending and has yet to settle.

## From funding to recovery

1. **Establish the credentials.** The client creates separate spending and recovery secrets and retains them securely. Register the spending key hash and establish recovery authority before exchanging the deposit. Reuse the original creation identifier if the response is lost.
2. **Fund the session.** Deposit a Credit Key or complete an OakGate QR payment. For a pasted token, Clear402 asks the mint to exchange incoming proofs for fresh proofs. It records the session’s claim on those proofs before making funds available. The original token cannot serve as a backup after the swap.
3. **Delegate spending.** Configure a compatible client with the Clear402 base URL and PBAK. Use `GET /v1/models` to discover eligible offers. Keep the Recovery Key outside the agent’s configuration, tool access and model context.
4. **Settle a purchase.** Clear402 reserves the tender, verifies the applicable terms and processes payment. The receiving wallet collects the settled charge. Clear402 verifies any change and records the replacement proofs and replayable result. Exact spending leaves a depleted session.
5. **Replenish or reconcile.** Inspect `GET /v1/session/balance`. A same-credit top-up can replenish an active or depleted session. For an interrupted purchase, preserve the original request identity and use the existing recovery flow. A new request can incur another charge.
6. **Close and collect.** The Recovery Key authorizes `POST /v1/session/close`. Closing freezes new spending. Pending purchases or top-ups must resolve before final collection. Repeating a completed close returns the same refund, if any. Redeem it once.

## Two ways to pay for the same service

For an offer supporting both paths, the operator can reuse pricing, execution and settlement infrastructure. A payment-aware client presents its proofs directly and manages its own change. A compatible OpenAI client sends a bearer API key to the gateway and leaves proof handling to Clear402. Offer availability and request formats can differ by path.

In the [live Goose test](../website/milestone-029.md), an unmodified client used one Prepaid Key through two funding events. The funder kept the Recovery Key. Four Qwen3 Coder calls across two questions cost 12 and 7 credits respectively. The session reconciled exactly.

| Clear Brazil Inference Credits | Amount |
| --- | ---: |
| Initial funding plus top-up | 100 + 100 |
| Settled purchases | 12 + 7 |
| Returned to OakGate on close | 181 |
| Remaining in the closed session | 0 |

## Trust and operating limits

- **Compromise.** A leaked PBAK can consume the full balance across calls, including later deposits. A per-call ceiling limits one request. Freeze a compromised session through closure before funding a replacement.
- **Custody.** The operator controls the proofs while funded. Dedicated allocation depends on the operator enforcing segregation and keeping customer proofs separate from working capital. The credential alone cannot establish solvency or exclusive custody.
- **Recovery.** The Recovery Key depends on a functioning provider, durable encrypted state and mint acceptance. It cannot recreate proofs from the secret alone. Protect it as withdrawal authority.
- **Commercial use.** A retailer could fund a separate upstream PBAK from its own capital while serving downstream sessions. This proposed arrangement needs independent settlement records at each tier. The Goose test demonstrated one funded session, not wholesale interconnection.

## Implementation references

[Session allocation and closure](../clear402/sessions.py) · [Inference settlement and replay](../clear402/session_inference.py) · [Funding and top-ups](../clear402/session_page.py)
