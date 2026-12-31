# 025 — Credit Keys and Prepaid Intelligence

**An API Key grants access. A Credit Key carries value.**

[Visitor overview](../website/milestone-025.md) · [Funded agents](004-funded-agents.md) · [Walletless operation](006-walletless-funded-agents.md) · [Provider pricing](021-clear402-as-a-reference-implementation-for-inference-providers.md)

[![The agent reuses its API Key as the provider records usage on an account. With a two-credit Credit Key, the agent buys one answer and saves a new Credit Key worth one credit.](../website/assets/credit-keys.svg)](../website/assets/credit-keys.svg)

## The naming decision

Use **Prepaid Intelligence** for the commercial offer. A person, agent
or device can buy AI services from a prepaid allowance. Use **Credit Key**
for the spendable instrument a client presents to Clear402.

In the original direct-payment example, the client
presents a Credit Key. The model processes inference tokens. Clear402
calculates the price in Inference Credits and returns any change as a
replacement Credit Key.

This brief names the existing Cashu payment flow. It introduces no new
key format, signing key, HTTP header or account system. Keep the Cashu
and API field names in protocol specifications, code and examples.

## Vocabulary

| Term | Meaning in Clear402 |
| --- | --- |
| Conventional API key | A credential a service recognizes to authorize requests under a configured account, project or policy. |
| Credit Key | A bearer instrument containing spendable value. In the Clear pilot, it is a Cashu token containing proofs for a specific credit identity. |
| Proof-Backed API Key (PBAK) | The Prepaid Key introduced in [029](029-ecash-backed-ephemeral-api-sessions.md). It authorizes spending against dedicated proofs held by Clear402. |
| Recovery Key | The funder’s separate authority to reconcile a pending purchase, close the session and collect unused value. |
| Inference Credit | One whole unit of a specific credit issued through Clear Brazil. Other credit identities can have different rates. |
| Inference token | A unit the model processes as input or generates as output. Cached input is a subset of total input. |
| Rate sheet | The provider’s accepted credit identities and prices for fixed services or metered usage. |
| Change | The unspent portion of the value presented for a settled purchase. Direct payment returns any change as a replacement Credit Key. A funded session retains change for the next purchase. |
| Funded Agent / Funded Thing | Software or a device given purchasing power to buy services within its allowance. |

[Current terminology](../website/concepts.md) · [034 — Proof-Backed API Keys](034-proof-backed-api-keys.md)

## Where the spending authority lives

An API Key can authorize calls against a prepaid balance, a subscription
or a billable account. The provider can enforce quotas and revoke the
credential. The client ordinarily keeps using the same key as the
provider updates its accounting records.

With a Credit Key, the client hands over spendable proofs. A compatible
provider can accept them without issuing a reusable account credential to
that client. The provider chooses which mint, unit and keyset it accepts.
Matching a friendly credit name alone is insufficient. A funded client can
use its remaining credits elsewhere only if another offer accepts them.

In the direct-payment experiment, the modified Goose client paid Clear402 with
a Credit Key. Clear402 can use the operator’s API Key to buy inference from
OpenRouter. Taskwell can also require sign-in to protect a workspace while
keeping payment separate from login.

## One purchase, three quantities

During [The Curious Corner](023-the-complete-lifecycle-of-a-funded-agent.md#the-curious-corner),
Goose started with a Credit Key worth 100,000 Inference Credits. The first
call settled at the 10,000-credit ceiling. Goose used the returned value
for its second call.

| Second call | Quantity |
| --- | ---: |
| Credit Key presented | 90,000 credits |
| Model input, including 6,208 cached tokens | 6,267 inference tokens |
| Model output | 300 inference tokens |
| Charge at the trial’s four credits per output token | 1,200 credits |
| Replacement Credit Key | 88,800 credits |

Both input rates were zero. The quoted rate determined the charge.
The holder’s balance reconciled as **90,000 = 1,200 + 88,800**.
At one credit per output token the same usage would cost 300 credits.
The [economics brief](024-the-economics-of-prepaid-intelligence.md)
compares historical settlements with alternative rate sheets.

## Client responsibilities

For a metered coding purchase with change, the client follows the
[Chat Completions contract](../website/api-reference/chat-completions.md#metered-inference).

1. **Discover and quote.** Check the offer, credit identity, rate version,
   maximum tender and spending ceiling. Verify the unpaid HTTP 402 quote.
2. **Reserve before sending.** Save the exact request, quote, original
   Credit Key and retry information securely. Send the Cashu token in
   `X-Cashu`, the quote in `X-Clear402-Metered` and the retry identifier in
   `Idempotency-Key`. Each has a different purpose.
3. **Verify settlement.** Check the receipt against the saved terms and
   reported usage. Require the right credit identity, an authorized charge
   and `payment.received = payment.charged + payment.change`.
4. **Keep the change.** Validate and durably save any
   `payment.change_token` before proceeding. If refreshing change, retain
   the pending refresh until it completes. An exact payment leaves no
   replacement key for that tender. Other holdings remain available.
5. **Recover ambiguous outcomes.** A timeout does not release the proofs.
   Resume the same operation or obtain verified cancellation before
   reusing the reserved value. Never submit a second purchase to recover
   an already settled answer.

## Treat a Credit Key like cash

Anyone who obtains a copy may spend it first. Copying the string creates
no additional value. Give separate agents independently spendable keys,
keep them out of prompts and logs, and protect storage and transport.
A per-call ceiling limits the agreed charge. The gateway still receives
the entire tender, so issue a smaller key when less value should be exposed.

An allowance bounds purchasing power on this path. It grants no file,
network or tool permissions. A client with another funding source can
continue spending from that source. A sponsor should decide separately
whether replenishment is manual or automatic.

[Funded subagents](022-funded-subagents-and-the-distribution-of-purchasing-power.md) · [Provider guide](../website/provider-guide.md)
