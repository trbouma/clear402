# 014 — Offering Prepaid Intelligence as an inference provider

**Provider integration proposal · TensorX as a worked example**

[Product overview](../website/provider-guide.md) · [From one account to none](../website/policy-briefs/accountless-inference.md) · [Clear402 boundary](009-funded-agent-harness-integration-and-autonomous-task-execution.md)

## The offer a provider could launch

Sell a pack of 100 short text answers to an organization. Let the organization
distribute the purchasing power to people, agents and devices. Each holder
can buy an answer without opening an inference account or receiving the
organization’s API key. The provider can keep selling metered API access to
customers who prefer it.

Start with one model, one credit program and one named route. Charge one
credit for one complete, non-streaming response within published limits.
Exclude tools, files, streaming and long conversations from this first offer.
A three-call assignment costs three credits even when the user sees one
final report. The harness chooses the work and enforces its budget.

This example describes a potential product. TensorX has not been integrated
or tested with Clear402. No partnership, resale permission or TensorX
acceptance of Clear credits is implied.

## Decide who operates the checkout

| Decision | Provider operates Clear402 | Distributor operates Clear402 |
| --- | --- | --- |
| Public endpoint | Provider publishes a separate prepaid hostname. | Distributor publishes its own hostname and offer. |
| Inference access | Use a dedicated service credential initially, or connect a private inference backend. | Use an approved commercial account and a dedicated upstream key. |
| Who accepts the bearer credit? | Provider’s receiving wallet. | Distributor’s receiving wallet. |
| Who bears the compute cost? | Provider measures its internal cost. | Distributor pays the provider under existing metered terms. |
| Commercial agreement | Provider sells packs directly or through a dealer. | Provider must permit this use. Distributor sets retail prices and handles support. |

**Recommended pilot:** the provider runs checkout. One sponsor buys a pack,
then distributes credits. This tests a new sales channel while leaving
existing account billing, API keys and applications alone. A distributor
can also prototype the customer experience independently where permitted.
That arrangement does not make the upstream provider a Clear merchant.

## Agree on the money flow

1. **Contract.** Specify the issuer, authorized treasurer, mint operator,
   receiving party, accepted mint URL, CMU and full keyset. Agree on the
   service limits, pricing period, support, refunds and unused credits.
2. **Fund.** In the provider-issued example, the dealer pays the provider
   for 100 credits. The treasurer authorizes issuance once against that
   order. Deliver tokens in appropriate denominations through a wallet.
   Never copy a single bearer token to several recipients.
3. **Distribute.** The dealer may sell packs at a markup or a sponsor may
   give them away. A harness can hold one token and reuse returned change.
4. **Consume.** The gateway settles payment into its receiving wallet.
   The treasurer reconciles collected units and retires redeemed provider
   credits under the program rules. A mint swap alone does not retire units.
5. **Reconcile.** Match prepaid orders, issued units, settled calls,
   returned change, outstanding units and retirements. Keep upstream usage
   and merchant receipts separate. Do not count a wholesale payment and
   the same credits coming back as two sales.

If the provider accepts **another issuer’s credits**, agree in advance on
redemption value, currency, limits, schedule and counterparty exposure.
The provider presents collected credits to the treasurer under that
agreement. Any fiat transfer happens outside Clear402. A mint’s ability
to validate a proof says nothing about the issuer’s ability to redeem it.

### A price the operator can defend

TensorX describes [account billing by input and output tokens](https://docs.tensorx.ai/billing).
Clear402 quotes the buyer a fixed amount per request. The operator carries
the difference. Set a maximum input budget including history and system
messages and an output ceiling the model actually honors. Apply those
limits before dispatch. Character counts alone cannot guarantee a token cap.

```text
maximum metered cost per call =
    (input limit × input rate per million
     + output limit × output rate per million) / 1,000,000
```

For illustration only, a dealer pays $8 for 100 credits and sells the
pack for $10. At one credit per answer the provider collects $0.08 per
answer at full use. If a bounded call costs at most $0.05, $0.03 remains
for gateway operations, unsuccessful calls, support and margin. The dealer
has a $2 gross spread before expenses. These are hypothetical figures,
not TensorX prices. Check actual metering, including any extra billable
tokens, before publishing an offer. Model failed and repeated calls too.

## Map TensorX onto the existing gateway

TensorX documents an [OpenAI-compatible base URL](https://docs.tensorx.ai/),
[model discovery](https://docs.tensorx.ai/api-reference/models) and
[chat requests](https://docs.tensorx.ai/api-reference/api-examples).
Use these as the upstream contract. The public buyer connects only to the
provider’s prepaid hostname.

```text
Existing customer ── API key ───────────────────────► Metered inference
                                                           ▲
Funded client ── token + request ──► Clear402 ── service key ┘
      ▲                                │
      └──── answer + change ───────────┤
                                       └── receiver wallet ↔ Clear mint
```

| Boundary | Required work |
| --- | --- |
| Provider account | Use a dedicated, spend-limited credential. Query authenticated GET /v1/models and GET /v1/model/info. Pin an available model ID and its capabilities. Verify quota separately from prepaid balance. |
| Adapter | Extend [hosted.py](../clear402/hosted.py) and [route loading](../clear402/routes.py). Allowlist https://api.tensorx.ai/v1 and the verified model ID format. Add secret injection to Compose and the provider startup checks. Existing adapters cover OpenRouter and Numes. A rate-sheet edit alone cannot add TensorX. |
| Upstream request | Construct a fresh POST /v1/chat/completions with the provider credential, upstream model ID, bounded messages and streaming disabled. Verify the supported output-limit field. Never forward the buyer’s headers, bearer value, retry key or change quote. Reject redirects, partial output and malformed completions. |
| Gateway | Configure a dedicated receiver, durable receipt database and recovery journal. Start with early replies disabled. Publish the model, provider, price, mint, CMU and keyset together. Enable change only after testing the mint’s zero-fee swap and restore support. |
| Consumer | A public listing enables discovery. Taskwell must separately approve the provider, model, credit identity, price and tender limit. An existing OpenAI client also needs payment and retry handling. |
| Operations | Track upstream calls, metered cost, completed payments, outstanding recoveries and latency. Redact credentials, tokens, change, retry secrets and content from logs and traces. |

### Proposed rate sheet

This example is a design sketch for the new adapter. Replace placeholders
with verified values. The ten-credit maximum limits the bearer value exposed
in a single pilot request. It does not increase the price.

```yaml
rates:
  - provider: tensorx
    model: "<verified-upstream-model-id>"
    lightning_sats: null
    prices:
      pilot: {price: 1, route_id: pilot-short-answer}
credits:
  pilot:
    mint: "https://mint.example.org"
    unit: "<approved-CMU>"
    keyset: "<full-active-keyset-id>"
```

```dotenv
CLEAR402_EARLY_REPLY=0
CLEAR402_CHANGE_LIMITS=pilot-short-answer=10
```

Use a separate pilot instance. On a shared instance preserve existing
limits and review the effect of any global setting. Keep the receiver,
route identity and quote stable for outstanding purchases.

### One purchase on the proposed prepaid endpoint

Discover the offer through GET /v1/models and verify GET
/api/terms?route=pilot-short-answer. Send the same request without funds
first and check the HTTP 402 challenge against the approved price and
asset. For an overpayment, persist the token, body, selection, quote and a
fresh private retry key before submitting the paid request.

```http
POST /v1/chat/completions?route=pilot-short-answer HTTP/1.1
Host: prepaid.example.org
Content-Type: application/json
X-Cashu: <cashuB-token-worth-10-approved-credits>
X-Clear402-Change: <change.quote-from-terms>
Idempotency-Key: <64-lowercase-hex-characters>

{"model":"<published-model-id>","messages":[{"role":"user","content":"Suggest a title for a neighbourhood garden workshop."}]}
```

Illustrative successful response excerpt, with asset details omitted.

```json
{
  "choices": [{"message": {"role": "assistant", "content": "Grow Together"}}],
  "settlement": "settled",
  "payment": {
    "received": 10, "charged": 1, "change": 9,
    "change_token": "<replacement-cashuB-token>"
  }
}
```

Validate the returned asset and amounts. Save the replacement securely
before marking the step complete. An exact one-credit payment omits the
change header and does not require a change token. Follow the
[API retry contract](../website/api-reference/chat-completions.md) for
ambiguous outcomes. Never start another purchase to recover a lost reply.

## What must be true before launch

**Compute exposure.** The current [gateway](../clear402/__init__.py)
checks proof state, requests inference and then settles. The mint check
does not reserve funds. A spent-in-flight token, invalid proof or failed
settlement can leave the operator paying for compute. A crash before the
answer is saved can also repeat upstream work. Limit request size,
concurrency, per-source traffic and aggregate spend. Start with a closed
distribution pilot and a stop switch for new orders that still permits
recovery. Do not promise exactly-once upstream execution.

**Data handling.** TensorX’s [platform overview](https://docs.tensorx.ai/)
describes zero data retention. Clear402 stores answers for replay, and
Taskwell can store reports. Never extend an upstream retention claim to the
whole product. Use synthetic prompts first. Resolve access controls,
encryption, retention, deletion and the recovery window before customer use.

**Operational acceptance.** Use one gateway process for the pilot. Back up
the receipt database, associated split journal and receiver credentials
securely and rehearse recovery in isolation.

| Test | Evidence required |
| --- | --- |
| Missing payment or wrong asset | Valid unpaid request returns 402. Wrong mint, unit or keyset cannot trigger inference. |
| Exact and excess payment | One credit settles once. Ten tendered returns nine in the same credit. Reconcile wallet receipts with mint state. |
| Lost response and restart | Retry the identical saved purchase. Recover the stored answer and change without a second debit. |
| Provider failure | Exercise quota errors, timeouts and truncated output. Check upstream charges separately from buyer payment. |
| Interrupted mint settlement | Retain the original claim and journal. Recover without issuing fresh funds. |
| Existing customers | Confirm existing metered traffic, prepaid sessions, other routes and recovery continue unaffected. |
| Economics | Compare total upstream spend including failures with settled service value. Reconcile issued, retired and outstanding credits with the treasurer. |

The pilot decision is whether one sponsor can distribute a pack, one
buyer can obtain service without provider registration, and the operator
can account for every unit and every metered call. Expand the catalogue
only after that reconciliation works.
