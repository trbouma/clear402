# 029 — Ecash-Backed Ephemeral API Sessions

**Phase 2 · Private funding and model discovery, disabled by default. Session inference is still planned.**

[Visitor overview](../website/milestone-029.md) · [Credit Keys](025-credit-keys-and-prepaid-intelligence.md) · [Funding Gateway](016-clear402-funding-gateway.md) · [Model discovery](026-automatic-model-and-rate-discovery.md) · [Self-hosted inference](027-self-hosted-prepaid-intelligence.md)

Can someone give a coding assistant a prepaid allowance by filling in
the two settings it already understands, a base URL and an API key?
Our [Goose integration](018-funded-software-development.md) showed how
a modified client can pay with ecash. This milestone proposes moving
custody of the unspent change to Clear402 so an unmodified client can
use the same offers.

## One payment engine, two ways to hold change

| Step | Native Clear402 today | Proposed funded session |
| --- | --- | --- |
| Present authority | Client supplies a Credit Key in `X-Cashu` | Client supplies a Session API Key as a bearer credential |
| Obtain payment proofs | Read the tender from the request | Load the session’s reserved proofs |
| Price and settle | Apply the selected offer, validate the answer and settle the charge | Use the same offer and settlement path |
| Keep the change | Client stores the replacement Credit Key | Clear402 stores the replacement proofs for this session |
| Spend again | Present the replacement key | Present the same Session API Key |

**The session is a temporary custodial ecash wallet.** Clear402 holds
a dedicated set of proofs and can spend them. The funder depends on the
operator to safeguard and return them. Native payment remains available
to clients that want to hold their own change between calls.

No customer account or pooled customer balance is needed. Bind each
session to one mint, unit and keyset. Derive available value from the
session’s spendable proofs, excluding reserved or unresolved proofs.
Receipts and cached totals support reconciliation. They never authorize
a spend independently of the proofs.

## Who holds which key?

A **Credit Key** carries spendable Cashu value. The two session credentials
grant different permissions over that value while Clear402 holds it.

| Operation | Session API Key | Recovery Key |
| --- | :---: | :---: |
| Discover compatible models and buy inference | Yes | No |
| Inspect available and reserved value | Yes | Yes |
| Close the session and collect unspent value | No | Yes |

Generate independent, high-entropy credentials and store only their hashes
for authentication. Keep the Recovery Key outside the inference client.
Anyone holding the Session API Key can consume the remaining allowance.
Anyone holding the Recovery Key can close the session and collect the
remainder. Neither credential grants local file or shell permissions.

## Phase 1 pilot

Use an isolated test deployment with synthetic funds. Set `CLEAR402_SESSIONS=1`
only with `CLEAR402_FUNDING_TOKENS=1`, durable encrypted gateway storage
and a pinned Clear Brazil Inference Credit refresh route. Keep the routes
private. The pilot has no public admission policy, automatic expiry or journal
cleanup. Preserve the `.funding` database and the receiver encryption secret.
Enabling the pilot against a real mint would swap real funds.

1. Generate three independent 32-byte random values locally, each encoded
   as 64 lowercase hex characters. Save the spending key (`sk-` plus the
   first value), recovery key (`rk-` plus the second), creation ID (third)
   and original token securely before sending anything.
2. Send `POST /v1/session/create` with `Authorization: Bearer rk-…`,
   `Idempotency-Key: <creation ID>` and an `application/json` body
   `{"token":"<cashuB or Bech32m>","api_key_hash":"<digest>"}`.
   The digest is lowercase SHA-256 hex of the spending key’s 64 ASCII
   characters after `sk-`. The spending secret stays on the client.
   The existing Inference Credit refresh maximum applies.
3. Read `GET /v1/session/balance` with either bearer key. Both creation
   and balance return `session_id`, `state`, `mint`, `unit`, `keyset_id`,
   `available` and `reserved`. Pending deposits have zero available value.
   An active session holds refreshed proofs. No spending is enabled yet.
4. Send an empty `POST /v1/session/close` with the Recovery Key as bearer.
   Save the returned `token` and `refund` amount. Request
   `X-Clear-Token-Format: bech32m` for sharing or omit it for cashuB.
   Repeating close returns the same proofs. Redeem them only once.

If creation is interrupted, repeat the original request with all the same
values promptly. Clear402 reuses its encrypted mint retry key, even after
restart. There is no background retry. Pending deposits cannot close.
After 24 hours from creation, unresolved deposits require operator review.
Treat `review_required` as uncertain and never submit a second deposit
as a substitute. Completed creation retries cannot reopen a closed session.

## Phase 2 discovery with Goose

With the same private pilot enabled, configure Goose’s built-in `openai`
provider with `OPENAI_BASE_URL` set to the test server’s `/v1` URL and
`OPENAI_API_KEY` set to the Session API Key. Keep the Recovery Key and
deposit outside Goose. Use synthetic credits only.

`GET /v1/models` with `Authorization: Bearer sk-…` returns an OpenAI
`list` with one entry per compatible coding model. Each entry identifies
text and tool support and includes a single `clear402` offer with its
pricing and coding limits. When the served context window is known,
`context_length` reports it in tokens. Discovery does not quote a prompt,
reserve credits or guarantee the balance can pay for a given request.

- Match the session’s mint, unit and keyset. Include fixed coding with
  change and structured metered offers. Exclude chat-only models, retired
  routes, paused offers and monitored models until they are online.
- Omit ambiguous model IDs even when only one of two coding offers is
  currently online. Never infer a pricing preference from availability.
- Invalid, pending or closed Session API Keys and Recovery Keys receive
  HTTP 401. Mixing session and direct payment headers or using catalogue
  selectors with a session returns HTTP 400. Public discovery still works
  without a key.

In a local test, the existing Goose binary used its standard OpenAI
provider and a synthetic spending key. It fetched `/v1/models` (HTTP 200)
and sent `openrouter://qwen/qwen3-coder` to `/v1/chat/completions` with
system and user messages, `stream: true` and `stream_options`. We also
observed `tools` and `tool_choice`. Phase 2 returns HTTP 400 with
`session_inference_disabled` before dispatch. Goose treats HTTP 403 as
bad credentials, so it would misreport this boundary.

No tool was executed. Streaming responses, tool-result round trips,
disconnect recovery and paid inference still need end-to-end verification.
The existing native coding path remains non-streaming.

## Target interface

These paths describe a candidate contract. The management operations run
outside the agent harness.

| Request | Authority and result |
| --- | --- |
| `POST /v1/session/create` | Funder supplies one Credit Key and a stable creation request ID. Establish recovery authority before swapping the deposit. Register the client-generated spending key hash and return the session ID, confirmed credit identity and value. |
| `GET /v1/session/balance` | Either session credential returns the state, unit, available value and any reserved value. Never return proofs here. |
| `POST /v1/session/close` | Recovery Key freezes new spending, resolves outstanding operations and returns any remaining value as a Credit Key. |
| `GET /v1/models` | With a Session API Key, list compatible active offers for the session. Preserve public discovery for existing clients. |
| `POST /v1/chat/completions` | With a Session API Key, select an eligible offer, reserve funds and return an ordinary completion. Keep change inside the session. |

The target client configuration is a base URL of
`https://compute.safebox.dev/v1` and `Authorization: Bearer <session-api-key>`.
Keep session credentials out of URLs, model context, upstream requests and
logs. Reject ambiguous requests containing both a session credential and
a direct payment. Preserve existing authentication and payment semantics
outside the new opt-in path.

For the pilot, expose one unambiguous route per client-visible model ID.
Resolve the model against active capabilities, the accepted credit identity
and the agreed pricing policy. If a model has multiple matching offers,
use a distinct alias or require the funder to select one. Never silently
switch providers, payment units or pricing modes.

## Follow the proofs through a session

1. **Fund.** The funding client saves a Recovery Key and an idempotency
   identifier before submitting value. One design is to generate both
   session credentials on the funding device and register their hashes.
   That lets the device retry a lost creation response without the server
   storing retrievable plaintext keys. Bind the creation ID to the same
   credentials and deposit. Reject conflicting retries. Persist the swap
   recovery data before contacting the mint. Activate only after swapping
   the deposit into fresh proofs under the session’s control.
2. **Reserve.** Serialize spending and closure per session. Verify the
   selected offer and bound the maximum charge, including applicable
   mint fees, before inference. Respect the remaining proof value, the
   per-call ceiling and the model limits. Reject an unaffordable request
   before dispatch. Allow one in-flight purchase per session.
3. **Settle.** Use the existing fixed-price or metered engine. Record the
   validated answer, quote and charge against a durable purchase ID.
   Allocate exact denominations when available. Otherwise swap to obtain
   provider revenue and session change. A proof’s denomination cannot be
   edited. Record each allocation once and keep the revenue wallet separate
   from all session funds.
4. **Recover.** Persist encrypted proofs, pending operations and swap
   recovery material across restarts. Reconcile an uncertain purchase
   before freeing its reservation. Replay a known request ID from its
   saved result. Identical prompts alone do not identify retries. Test
   clients that automatically retry without a stable request ID before
   claiming duplicate-charge protection for them.
5. **Close.** Stop admitting purchases before waiting for any pending one.
   Invalidate spending authority and make the remaining proofs available
   through a recoverable, encrypted refund result. Repeating the authorized
   close returns the same result without another withdrawal. A zero balance
   closes without a token. A later spending expiry must preserve recovery
   rights. Never log proofs, credentials or refund bodies.

For example, a deposit of 100,000 Inference Credits and settled charges
of 63,000 would leave 37,000 for the funder, assuming zero fees. This is
illustrative. For a fee-bearing unit, reconcile the deposit to provider
revenue, mint fees and remaining value separately.

## Implementation sequence and acceptance tests

1. **Session storage and funding.** Start with Clear Brazil Inference
   Credits and one mint per session. Test interrupted deposits, duplicate
   creation, proof isolation and a lost first response with synthetic funds.
2. **Client compatibility.** Add bearer authentication and model discovery.
   Record what an unmodified Goose client actually sends. Verify model
   selection, system instructions, tool calls and tool results. Clear402’s
   current coding path is non-streaming. If the client requires streaming,
   bound output before starting and define how disconnects settle before
   enabling that client.
3. **Funded inference.** Try Qwen3 Coder through OpenRouter, then Qwen3 8B
   on Boumster when available. Verify that the session retains change,
   the provider receives the matching revenue and no upstream credential
   reaches the client. Test insufficient funds, concurrent calls, an
   offline provider and interruption before and after a mint swap.
4. **Closure and recovery.** Deny withdrawal with the spending key and
   inference with the recovery key. Race closure against a pending request.
   Lose the refund response, retrieve it again, accept the remaining
   Credit Key into OakGate once and verify the closed spending key fails.
5. **Funding page.** Add an OakGate QR option through the Funding Gateway.
   Keep both funding and withdrawal outside the harness. Show the custody
   warning and require the funder to save recovery access before payment.
6. **Interoperability.** Repeat with a second unmodified client such as
   OpenCode. Publish the tested client versions, required settings and
   limitations. Run native payment, change, cancellation and replay tests
   alongside the session tests.

Defer top-ups, key rotation, parallel purchases within one session,
automatic expiry and multi-mint sessions. A later **1,000-sat** trial
should exercise fee accounting and verify that the chosen sat offer’s
tender limits and coding capabilities suit the client. No claim of
unmodified-client compatibility follows from the earlier native Goose tests.
