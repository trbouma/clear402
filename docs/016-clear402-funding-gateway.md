# 016 — Clear402 Funding Gateway

**Experimental implementation · Disabled by default · Taskwell reference scenario**

[Funding API](../website/api-reference/funding.md) · [Clear payment receiver](https://github.com/trbouma/clear/blob/main/docs/MINT-ASSISTED-PAYMENT-REQUESTS.md)

Taskwell uses Clear402 for Clear Brazil Inference Credit QR deposits and
change refresh. Phase 2A lets the operator add other Clear credits and
mints independently of inference pricing. Existing clients can continue
using the original Inference Credit offer.

[Visitor overview](../website/milestone-016.md) · [Direct token payments](015-enabling-funded-agents-in-third-party-harnesses.md) · [Architectural boundary](009-funded-agent-harness-integration-and-autonomous-task-execution.md)

## The missing step before the first purchase

A funded harness can already discover a model, send a bearer token to
Clear402 and save the change. How does it get the first token, or replenish
one, without also implementing a payment inbox?

Hosted Taskwell displays a QR code for OakGate. For Inference Credits,
Clear402 delegates incoming payments to Clear. Other routes can still use
the original Stroma inbox. Moving those clients to the gateway is a
separate rollout. Taskwell keeps its working balance, user sign-in and assignment
budgets. A client that already has a token can continue to pay directly.

## Phase 2A — Multiple mints and credits

Keep `CLEAR402_FUNDING_SOCKET` for the original Inference Credit route.
Set `CLEAR402_FUNDING_ROUTES` to a JSON array of **additional** approved
credits. Leave both settings empty to disable funding. By default, a configured
route must match an existing Clear inference policy by mint URL, CMU and full
keyset. An explicit per-credit `session_funding` pin can also enable funding
before a model accepts the credit. See the ClearCare configuration in
[029](029-ecash-backed-ephemeral-api-sessions.md). Several models can share
one credit. Rates remain in the rate sheet.

This example adds the Clear Brazil credit alongside Inference Credits on
the same private connection. It also enables token operations for ImagineIF
on a separate socket once that socket is provisioned. Set
`CLEAR402_FUNDING_TOKENS=1` and use the array as one single-quoted line
in the Compose environment file. Verify all pins before enabling.

```json
[
  {
    "mint": "https://brazil-mint.safebox.dev",
    "socket": "/app/data/brazil.sock",
    "receiver": "npub146jxggcq8l034yjdsydzuwe4c3n5sc7zpk6msrsh4r9ar4n0flzstw7vl7",
    "relay": "wss://spurline.safebox.dev",
    "credits": [{
      "unit": "cmu-0021d2d6267eec95",
      "keyset_id": "01340db02a2c4e5a08056b788f3462898d676e58f7b37c5032c503fb2ccc3fb793"
    }]
  },
  {
    "mint": "https://clear.safebox.dev",
    "socket": "/app/data/clear.sock",
    "credits": [{
      "unit": "cmu-00edb0f368474cc2",
      "keyset_id": "01e1d7fa7201104d180a8c8e4f1bc00e0c67b8a662b4e5e8d950914651b3d40dfa"
    }]
  }
]
```

- Provision one authenticated private connection per mint. All credits on
  that mint share the socket and receiver configuration. Duplicate unit
  and keyset pairs or conflicting pins prevent startup.
- Omit both receiver and relay for token operations alone. Enable QR
  operations by adding both pins after the mint can receive payments.
  Confirm the receiver, relay and mint URL independently. An advertised
  operation describes configuration. Check the connection separately.
- Check `GET /info` for `funding_credits` and verify each entry before
  directing clients to it. Keep the original `funding` object for older
  clients. No client-supplied mint address selects a network destination.
- Quote status and claim use the encrypted record, including its credit
  identity and receiver. Old records retain the original Brazil pins.
  Preserve the same database, cipher key and configured routes through
  recovery. Drain active requests before removing or changing a route or
  rolling back to single-credit software. Never redirect a pending claim
  to another mint. No schema conversion is required.

## Three QR funding operations

The pilot exposes these routes only when configured. Start with
fixed-amount requests for existing Clear credits. Advertise funding only
for explicitly supported credit identities. An inference offer alone
does not imply funding support.

| Operation | What Taskwell sends | What Clear402 returns |
| --- | --- | --- |
| `POST /v1/funding/quote` | Selected credit identity, amount, private claim verifier and creation retry key | Quote ID, public payment request for QR display, confirmed terms and expiry |
| `GET /v1/funding/quote/{id}` | Quote ID and private authorization | Status and expiry, without bearer notes |
| `POST /v1/funding/claim` | Quote ID, private claim authorization, retry key and optionally one existing token | A recoverable token result with mint, CMU, full keyset ID and amounts |

### Operation-specific limits

Taskwell 005 Phase 3 starts with a larger QR allowance at the gateway.
Clear402 accepts a quote for up to 100,000 Clear Brazil Inference Credits
only when the configured mint, unit and full keyset match the pinned
identity. A QR-enabled entry in `GET /info` advertises this override as
`max_quote_amount`. Clients fall back to `max_amount` (1,000) on older
gateways and for all other credits. The legacy `funding` entry and the
matching `funding_credits` entry agree.

For more than 1,000 credits combined, omit the existing token from the
first claim. Store the returned token separately. The original claim
credential and retry key recover that same result after an interruption.
The QR limit grants no increase in consolidation, split, refresh, inference
tender, per-call spending or client storage limits.

The complete client workflow adds these three operations between existing
[model discovery](../website/api-reference/models.md) and
[paid inference](../website/api-reference/chat-completions.md).
Consolidation remains part of a combined claim. No gateway balance
account or long-lived customer API key is required.

## Optional token operations for devices and harnesses

Set `CLEAR402_FUNDING_TOKENS=1` alongside the private funding socket
to register [three additional POST routes](../website/api-reference/funding.md#optional-token-operations).
The default is off. Keep the same proxy restrictions and protect request
bodies and retry keys. Resolve pending exchanges before disabling access.

- `/v1/funding/refresh` replaces a token at equal value.
- `/v1/funding/split` lets a device such as SmartThing set aside one
  credit for the Float and retain the remainder.
- `/v1/funding/checkstate` returns proof states using public IDs alone.

Clear402 checks the pinned credit identity and validates exchange outputs
for conservation of value and distinct secrets. Clear owns atomic settlement
and encrypted 24-hour replay. The caller keeps the original request and
key until replacements are durably saved. Proof status cannot recover a
lost result. No inference, quote, wallet deposit or assignment is involved.

A disposable Clear rehearsal refreshed eight test credits, split one from
seven, then replayed the same split after restarting the gateway. The
originals were spent and both outputs were unspent.

## A Taskwell top-up

Taskwell holds 75 Clear Brazil Inference Credits. Its user wants another
100. A quote funds that user's working balance independently of a particular
model or assignment.

1. **Request.** Taskwell saves the user binding, retry key and private
   claim credential before sending the request. Clear402 resolves the
   selected identity to an approved Clear mint. Clear creates a single-use
   NUT-18 request with its designated receiving identity and relay.
2. **Pay.** Taskwell displays only the public request. OakGate scans it,
   presents the amount and credit to the payer, and sends existing Mint
   Notes to Clear. The QR contains no claim authority.
3. **Check.** Taskwell polls Clear402. Clear reports `UNPAID` or
   `DETECTED` until it verifies the exact payment. A relay event can
   trigger an in-transit indicator. Only a committed swap and durable
   replacement token justify `PAID`. An unpaid request may expire.
4. **Claim.** Taskwell can collect the 100-credit token alone. If it
   reserves its compatible 75-credit token and includes it in the claim,
   Clear402 can ask Clear to consolidate both into one 175-credit token.
   The mint exchanges existing notes. Circulation stays constant.
5. **Save.** Taskwell checks identity and totals, replaces any consumed
   input and records the deposit once in a single local transaction.
   Show success only after that commit. A top-up grants no permission
   to start an assignment.

Illustrative result for a consolidated claim, with identifiers shortened.
Only the newly funded 100 counts as a deposit.

```json
{
  "quote": "example-quote",
  "status": "CLAIMED",
  "mint": "https://brazil-mint.safebox.dev",
  "unit": "cmu-…",
  "keyset_id": "…",
  "funded_amount": 100,
  "amount": 175,
  "token": "cashuB…"
}
```

If the user next approves a one-credit call and the offer accepts 175
credits with change and no fee, Taskwell saves the returned 174-credit
token. Keep assignment caps independent of the value tendered.

## Recovery is part of the gateway

- **Bind the quote.** Pin the mint, CMU, full keyset, amount, expiry and
  claim verifier. Issue independent, unpredictable per-quote credentials.
  Do not use a public quote ID as proof of ownership. Keep tokens and
  secrets out of URLs, logs, caches, prompts and model-provider traffic.
- **Retry the same operation.** Preserve the same creation and claim
  bindings across gateway restarts. Reject a changed amount or different
  input on replay. Clear must serialize competing payments and retain
  paid results independently of unpaid expiry. `CLAIMED` must still
  allow authorized recovery after a lost response.
- **Protect the existing balance.** Offer consolidation only within the
  mint's limits and for the same credit identity. Support a plain claim
  when consolidation is unavailable. After submitting a combined claim,
  keep the original reserved until its fate is known. Never return an
  intermediate token that may already have been spent.
- **Journal both steps.** If claim and consolidation are separate mint
  calls, persist encrypted progress and stable upstream retry keys before
  each call. A crash between calls must resume the same operation. A
  replay of a completed combined claim returns the identical final token.
  Start with plain claims until this recovery path is proven.
- **Reconcile uncertainty.** Distinguish an unconfirmed outcome from a
  definitive rejection. Preserve proof of deposit by quote ID even
  after the received token has been spent. Agree on recovery windows,
  acknowledgment and late-payment handling before enabling the pilot.

## Where trust moves

Clear owns the receiving inbox, validation, swap and recovery of Mint
Notes. Clear402 routes only to configured mints and can spend any plaintext
bearer token it handles. Taskwell must trust that gateway and protect its
own stored tokens. A gateway that sees change and refreshes it on the
client's behalf cannot provide the same independence as a client refreshing
directly. Keep direct payment and existing wallet flows available.

## Deployment and recovery

The gateway uses a private connection even when the mint also offers public payment requests.
Connect through a **private Unix socket** forwarded over an authenticated
tunnel to Clear Brazil's public-service loopback port 3339. Never expose
the operator port, a Docker socket or an unrestricted proxy. The socket
is a trusted HTTP transport. Its provisioning, peer verification and
supervision belong to the operator.

1. Keep `CLEAR402_FUNDING_SOCKET` empty until ready. Back up the current
   data directory and receiver key. Require a matching Brazil Inference
   route and real gateway mode. Restrict external `/v1/funding/` traffic
   to pilot clients at the reverse proxy. Apply rate limits and disable
   credential and body logging. The pilot has no customer account gate.
2. With the existing Beelink data bind mount, a supervised SSH local
   forward can listen at `$CLEAR402_DATA_DIR/brazil.sock` on the host.
   Direct the forward to `127.0.0.1:3339` on the Brazil VM. Use a
   dedicated restricted forwarding identity and trusted host key.
   Allow container UID 10001 to connect. Keep SSH credentials outside the
   container. Exclude this ephemeral socket from backup archives.
3. Set `CLEAR402_FUNDING_SOCKET=/app/data/brazil.sock` inside Compose.
   The original route contacts only that socket. It rejects redirects and
   verifies the QR's expected recipient, Spurline relay and credit terms.
   There is no fallback to the public mint. Verify the receiver pin
   before enabling. A missing tunnel interrupts funding only. Discovery
   in `GET /info` reports configuration, not connectivity.
4. Store the SQLite file at `<CLEAR402_DB>.funding` with the other
   persistent data. It holds quote IDs, retry fingerprints and encrypted
   progress and results under the receiver cipher. Back it up consistently
   with the receiver key held separately. Never start a second independent
   journal for the same quotes. The gateway retains results until an
   operator retention policy is introduced.
5. On interruption, repeat the identical operation. The caller keeps
   the private claim credential. A combined claim saves the old token
   before collection and saves both inputs and a stable retry key before
   consolidation. The final journal update replaces these with the result.
   Unknown outcomes beyond the safe replay window require manual review.
   Stop issuing quotes and resolve all outstanding deposits before
   disabling funding or changing receiver keys. Preserve the journal.

## Verification

Disposable tests exercise private socket transport, unpaid status,
credential checks, incompatible credits, concurrent claims and lost
responses. A separate local rehearsal used an isolated Clear mint,
synthetic NIP-17 delivery and a 75 + 100 consolidation. The gateway
returned the same 175-credit result after restarting. No production
credits were used.

## Remaining Taskwell acceptance criteria

1. Exercise quote, scan, payment and plain claim with OakGate and a
   disposable Clear mint. Verify unchanged supply and one Taskwell deposit.
2. Test stolen QR data, duplicate scans, late payments, mixed credits,
   concurrent claims and interrupted responses. Verify 75 + 100 = 175
   exactly once, including crashes between claim and consolidation.
3. Run a paid assignment and recover its change with Taskwell's payment
   network access restricted to Clear402. Cover SDK change refresh as
   well as QR funding. Keep the existing payment interface compatible.
4. Drain old Taskwell inbox requests and recovery journals before removing
   Stroma and direct mint access. Keep Taskwell sign-in separate.
