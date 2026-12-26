# 016 — Clear402 Funding Gateway

**Design proposal · Reference application · Taskwell**

[Visitor overview](../website/milestone-016.md) · [Direct token payments](015-enabling-funded-agents-in-third-party-harnesses.md) · [Architectural boundary](009-funded-agent-harness-integration-and-autonomous-task-execution.md)

## The missing step before the first purchase

A funded harness can already discover a model, send a bearer token to
Clear402 and save the change. How does it get the first token, or replenish
one, without also implementing a payment inbox?

Hosted Taskwell already displays a QR code for OakGate. Today Taskwell
creates the request, receives encrypted transfers through Stroma, checks
the mint and refreshes the incoming notes. Its SDK also contacts the mint
to refresh change. The proposal moves these network interactions behind
Clear402. Taskwell keeps its working balance, user sign-in and assignment
budgets. A client that already has a token can continue to pay directly.

## Three new operations

These are proposed routes, unavailable in the current API. Start with
fixed-amount requests for existing Clear credits. Advertise funding only
for explicitly supported credit identities. An inference offer alone
does not imply funding support.

| Operation | What Taskwell sends | What Clear402 returns |
| --- | --- | --- |
| `POST /v1/funding/quote` | Selected credit identity, amount, private claim verifier and creation retry key | Quote ID, public payment request for QR display, confirmed terms and expiry |
| `GET /v1/funding/quote/{id}` | Quote ID and private authorization | Status and expiry, without bearer notes |
| `POST /v1/funding/claim` | Quote ID, private claim authorization, retry key and optionally one existing token | A recoverable token result with mint, CMU, full keyset ID and amounts |

The complete client workflow adds these three operations between existing
[model discovery](../website/api-reference/models.md) and
[paid inference](../website/api-reference/chat-completions.md).
Keep refresh, splitting and consolidation internal. No gateway balance
account or long-lived customer API key is required.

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

## Acceptance criteria for the reference implementation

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
