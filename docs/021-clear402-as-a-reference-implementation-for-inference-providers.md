# 021 — Clear402 as a Reference Implementation for Inference Providers

**Architecture brief · Working pilot at [compute.safebox.dev](https://compute.safebox.dev/)**

[Visitor overview](../website/milestone-021.md) · [014 · Provider integration](014-provider-integration.md) · [019 · Metered inference](019-metered-inference-and-usage-based-settlement.md) · [020 · Funded harnesses](020-economic-awareness-in-funded-agent-harnesses.md)

## The experiment

What would an inference provider have to operate to sell a single answer to
a customer it has never met?

At compute.safebox.dev we take the provider’s seat. We publish the models,
decide which credits buy which services, set retail prices and settle
purchases. We run some inference locally and buy some from upstream
services. This lets us test the commercial and technical decisions a
provider faces before investing in a fleet of accelerators.

**The part another provider can adopt is the payment interface.** A
neocloud can offer prepaid access alongside its existing API keys, connect
that interface to its own inference servers and keep its customer
relationship. It need not send traffic through our deployment.

## One sale, two sets of accounts

In a live coding session, Goose presented a token worth 80,000 Inference
Credits. DeepSeek Flash processed 1,902 input tokens and produced 61 output
tokens requesting a file inspection. At one credit per token, Clear402
charged **1,963 credits** and Goose saved **78,037 credits** in change.
The next request exceeded the input budget before payment. A later attempt
hit the output limit and verified cancellation released the reservation.

The first purchase delivered a model turn. The dashboard still needed
repair. A provider selling completed assignments would need a separate
definition of delivery and a way to verify it.

| Question | Customer side | Provider side |
| --- | --- | --- |
| What was bought? | One model response under a quoted offer | Compute to produce that response |
| Who pays? | Goose presents Clear Brazil Inference Credits | The operator spends from its Numes BTC account |
| What records the cost? | Clear402 receipt and returned change | Upstream usage and billing records |
| Who carries the risk? | The holder protects the bearer token | The operator covers procurement, failures and any gap between cost and credit value |

The 1,963-credit charge tells us nothing by itself about the operator’s
margin. A credit’s value to the provider depends on the terms it has
agreed with the issuing treasury. The one-to-one rate is a pricing
experiment, not a conversion rate to satoshis.

## Live test · Bitcoin Savings Dashboard

On 27 December 2026, Goose completed the Bitcoin Savings Dashboard using
Qwen3 Coder 480B through OpenRouter. Clear402 settled three calls for
**16,361 Inference Credits**. Goose used the change from each call to
fund the next one. The operator held the OpenRouter key.

### Why pass-through mattered

In an earlier standard-mode attempt, the gateway budgeted 7,451 credits
for input based on request size. That left 2,549 output tokens under
the 10,000-credit ceiling. Qwen reported only 1,662 input tokens but
hit the output limit mid-response. Verified cancellation released the
60,564-credit balance. The table covers only the subsequent successful run.

Goose opted into [pass-through coding](../website/api-reference/chat-completions.md#pass-through-coding)
with `X-Clear402-Metering: pass-through`. The offer allowed up to 16,384
output tokens per call. The second call produced 3,871 output tokens
and still cost only 7,180 credits including input.

| Call | Input tokens | Output tokens | Credits charged | Credits returned |
| --- | ---: | ---: | ---: | ---: |
| 1 | 1,650 | 50 | 1,700 | 58,864 |
| 2 | 3,309 | 3,871 | 7,180 | 51,684 |
| 3 | 7,219 | 262 | 7,481 | 44,203 |
| **Total** | **12,178** | **4,183** | **16,361** | **44,203 remaining** |

At one credit per input or output token, each call settled at its full
metered price. The 10,000-credit ceiling applied independently to each
call. Clear402’s three receipts reconciled with Goose’s available balance
of **44,203 credits**, with no payment pending.

The operator bears the cost of any usage above the buyer’s per-call
ceiling in pass-through mode. No call reached that ceiling here.
Evaluating the operator’s margin still requires OpenRouter billing data
and the treasury’s redemption terms.

## Three ways to supply the same storefront

| Pilot example | How the operator supplies inference | What the operator manages |
| --- | --- | --- |
| Gemma 3 via Ollama | Runs a local model | Hardware, electricity, utilization and uptime |
| Mistral Small and Qwen3 Coder via OpenRouter | Buys hosted inference from a dollar-funded account | Upstream credentials, rates and availability |
| DeepSeek Flash via Numes BTC | Buys hosted inference from a bitcoin-funded account | Satoshi balance, usage charges and provider limits |

The model and route can be visible to the buyer. The upstream account
stays with the operator. Running a model locally removes the upstream
invoice while leaving the cost of serving it.

## Normalizing Inference Costs Through a Common Credit Unit

**Keep the credit unit stable and set the exchange between credits and
model tokens in the provider’s rate sheet.** The treasury can issue one
credit for an entire catalogue. The provider can price each model according
to its serving costs, the value of its capabilities and the margin needed
to operate it.

For each offer, the provider selects the same mint, unit and keyset, then
sets separate rates for uncached input, cached input and output. This lets the provider change the
price of generating a long answer independently of the price of reading a
long document. Adding a model or repricing future calls requires no new
credit issuance. Holders keep the same number of credits, though what
those credits can buy may change.

### Example provider rate sheet

These illustrative prices assume all five models accept the same Inference
Credit. They are separate from the live offers at compute.safebox.dev.

Rates are in **credits per million tokens**. Cached input is the part of
the prompt the provider reports reusing. A token counts in only one column.

| Model | Uncached input | Cached input | Output |
| --- | ---: | ---: | ---: |
| Gemma 3 1B | 10,000 | 1,000 | 20,000 |
| Llama 3.1 8B | 50,000 | 5,000 | 100,000 |
| Mistral Small 24B | 100,000 | 10,000 | 400,000 |
| DeepSeek Flash | 1,000,000 | 1,000,000 | 1,000,000 |
| Premium reasoning model | 2,000,000 | 200,000 | 8,000,000 |

### How far would 100,000 credits go?

Assume every call uses 2,000 uncached input tokens and 500 output tokens.
Each row shows how many complete calls the same starting balance could
buy if spent entirely on that model.

| Model | Credits per call | Calls | Credits left |
| --- | ---: | ---: | ---: |
| Gemma 3 1B | 30 | 3,333 | 10 |
| Llama 3.1 8B | 150 | 666 | 100 |
| Mistral Small 24B | 400 | 250 | 0 |
| DeepSeek Flash | 2,500 | 40 | 0 |
| Premium reasoning model | 8,000 | 12 | 4,000 |

## Pricing the same model for different customers

An agent that repeatedly reads a project has a different usage pattern
from a service that generates long reports from short prompts. A provider
can keep the model and accepted credit identity fixed while changing which
work the customer pays for. A lower cached rate rewards reuse when the
backend reports a cache hit. Free input makes the bill depend on answer
length alone. A higher output rate can make long answers more expensive.

### Reprice a real call

On the second call of [The Curious Corner](023-the-complete-lifecycle-of-a-funded-agent.md#the-curious-corner),
Qwen3 Coder through OpenRouter reported 6,267 prompt tokens, including
6,208 cached tokens. That leaves **59 uncached tokens**. Qwen generated
300 output tokens. Here is the same usage under three alternative rate
sheets, in credits per million tokens. Only the last row was billed.

| Offer | Uncached input | Cached input | Output | Credits charged |
| --- | ---: | ---: | ---: | ---: |
| Uniform pricing | 1,000,000 | 1,000,000 | 1,000,000 | 6,567 |
| Discount cache reads | 1,000,000 | 100,000 | 1,000,000 | 980 |
| Output only, live trial | 0 | 0 | 4,000,000 | 1,200 |

The cache discount would have cost 59 + 620.8 + 300 = 979.8 credits,
rounded up to **980**. In this example it beats free input because the
output-only offer charges four times as much for writing.

### Configure and settle the offer

The live Qwen trial used these fields in its
[metered rate sheet](../website/deployment.md#metered-rate-sheet).

```yaml
input_per_million: 0
cached_input_per_million: 0
output_per_million: 4000000
```

For `metered-v2`, the output rate must be positive. The cached rate can
range from zero to the uncached rate. Omitting the cached field preserves
the two-rate `metered-v1` calculation. Clear402 treats a missing provider
cache count as zero and rejects invalid counts before settlement.
It rounds the combined amount up once per call.

```text
uncached = prompt_tokens - cached_tokens
weighted = uncached × input_per_million
         + cached_tokens × cached_input_per_million
         + completion_tokens × output_per_million
price = ceil(weighted / 1,000,000)
```

Goose discovers the offer, checks the quote and verifies settlement against
the saved terms. A compatible client can follow rate changes without a
rebuild. New purchases require fresh quotes. Recovery keeps the original
rates even after repricing.

### Test the ceiling as well as the rate

Standard mode budgets for a cache miss. At four credits per output token
and a 10,000-credit ceiling, free input leaves room for 2,500 output
tokens. In pass-through mode the first homepage call produced 4,371
output tokens. The ceiling reduced the charge from 17,484 to 10,000.
Together the two calls cost **11,200 credits**, leaving **88,800**.

Before publishing a price, replay representative usage counts against
candidate rates. Track how often the ceiling applies and compare collected
credits at the treasury’s redemption terms with actual serving costs.
The provider pays for input even when it gives customers free reads and
covers usage above the pass-through ceiling.

## The provider contract demonstrated today

1. **Publish an offer.** Associate a model or service with accepted credit
   identities and a price. Bind each identity to the mint, unit and keyset.
   A shared display name alone cannot establish acceptance.
2. **Quote the work.** A compatible client can discover offers and request
   an unpaid HTTP 402 challenge. For metered coding, the client chooses a
   per-call ceiling. The gateway checks the request against the offer.
3. **Present payment.** The client reserves its bearer token locally and
   submits it with the quote and retry key. Clear402 checks the payment
   and calls the selected backend. The backend receives the inference
   request without the customer’s payment token.
4. **Settle and return change.** A packaged service can charge a fixed
   price. Metered inference uses the quoted rates and
   reported usage, rounding the total up once to whole credits. The client
   verifies the receipt and saves any returned token for its next call.
5. **Resolve interruptions.** A client with an uncertain result keeps the
   payment reserved. It can recover the same purchase or request verified
   cancellation when eligible. An HTTP error alone cannot release funds.

[Clear](https://trbouma.github.io/clear/) operates the mint. Treasuries
authorize issuance and agree on redemption terms with parties willing to
accept their credits. OakGate can put funds in a customer’s hands.
Clear402 sells the service. The harness or device chooses the work and
keeps its remaining value. A customer can pay without a Clear402 account
or provider key. Individual applications can still require sign-in.

## What the three clients taught us

- **SmartThing · Funded Things.** A CrowPanel can purchase a World Brief
  and receive a local top-up. A fixed price makes the number of remaining
  briefings easy to understand.
- **Taskwell · Funded Agents.** A working balance can fund several
  assignments. Discovery must connect the credit a customer already
  holds to the models that accept it.
- **Goose · Funded Software Development.** A coding turn can include tools,
  file contents and earlier messages. Input volume and output length vary
  enough to make a flat retail rate risky. The harness can retain its
  familiar workflow while its payment adapter handles change and recovery.

## What a direct provider could improve

Standard mode estimates input conservatively and limits output accordingly. The 100,000-credit maximum tender and 10,000-credit
per-call ceiling serve different purposes. The entire token reaches the
gateway, so the ceiling limits the agreed charge while the holder still
trusts the gateway with the tender.

A provider running its own model could count the formatted request with
the actual tokenizer, account for cache hits and enforce output limits
inside the serving engine. That could reduce refusals of affordable
requests. Providers offering pass-through need to decide how much
excess usage they can afford to cover.

Before offering credits commercially, reconcile settled credits against
actual upstream bills or local serving costs, including failed requests.
Agree on redemption, distribution rights, support and abuse controls.
The pilot demonstrates payment and delivery across several backends.
Profitability and production capacity require separate evidence.

[Integration guide](../website/provider-guide.md) · [Chat Completions API](../website/api-reference/chat-completions.md) · [Funding Gateway](016-clear402-funding-gateway.md)
