# Docker deployment

Run one Clear402 container per receiving wallet and receipt database.
The supplied Compose file publishes port 3341 on host loopback by default. See [Beelink and VPN](beelink.md) for a remote model or proxy. It connects
to the existing Clear mint at `https://clear.safebox.dev`. The mint, relay
and model server run independently.

## Prepare the receiver

1. Install Docker with Compose and start the engine. Clone the [Clear402 repository](https://github.com/trbouma/clear402) and work in its root.
2. Initialize a dedicated receiving wallet in [Safebox-Acorn](https://github.com/trbouma/safebox-acorn). Keep the recovery material private. The gateway loads this wallet from its existing home relay.
3. Prepare the files once. Paste only the receiving wallet's nsec into the private file using a local editor. Keep mint, operator and treasurer keys out of the gateway.

```sh
umask 077
mkdir -p private
cp -n .env.example .env
touch private/receiver.nsec
chmod 700 private
chmod 600 private/receiver.nsec .env
```

Set `CLEAR402_RELAY` in `.env` to the wallet's home relay URL. Use a trusted
relay reachable from the container. On Linux, Compose file secrets retain
host permissions. Grant the container user (UID 10001) read access to the
key file, for example with `sudo setfacl -m u:10001:r private/receiver.nsec`.
Keep the containing directory private.

## Optional OpenRouter routes

Leave existing routes unchanged to keep using Ollama. An API key alone never
sends questions to OpenRouter. For a hosted pilot, add an offer to a private copy of the routes file. You can
[reuse a credit with a new route ID](routes.md#one-credit-several-models). Keep the existing routes and
their order so prepaid balances, active chats and pending QR payments still
work. Changing a route's provider or model changes its purchase identity.

1. Copy `deploy/routes.yaml` to the untracked `routes.yaml` if you use the
   supplied defaults. Set `CLEAR402_ROUTES=./routes.yaml` in the server's
   private `.env`. Keep `CLEAR402_MODE=ollama` for live inference, including
   mixed installations. Preview and paid-stub remain scripted.
2. Set `CLEAR402_OPENROUTER_API_KEY` in that private `.env`. Never put it
   in routes, client code or version control. Protect Compose inspection
   output because it can include environment secrets.
3. Include the usual mint, unit, keyset and price in the new entry.
   Set these two fields using a current [OpenRouter model ID](https://openrouter.ai/models).

    ```yaml
    provider: openrouter
    model: "openai/gpt-4o-mini"
    ```

4. Run the model checks below. The standard check lists models. Adding
   `--probe` sends a test prompt to each configured model and can incur
   charges. Check that the chat displays the hosted processing notice.

OpenRouter and its downstream provider receive the question, system prompt
and enabled conversation history. Clear402 excludes payment headers and
wallet credentials. There is no automatic fallback between providers.
Clients should echo the exact model identifier from `/api/terms` for QR
and prepaid requests, including the `openrouter://` prefix.
Browser clients also send this identifier in `X-Clear402-Model` on hosted
`/api/chat` requests. Preserve that header through the proxy. A stale tab
must reload and review the provider if the server returns a model conflict.

The optional `CLEAR402_OPENROUTER_MAX_TOKENS` limits output per request
(default 384, range 1–8192). Truncated responses count as generation
failures. Allow enough room for reasoning models. Set a spending limit
on the provider account and account for input history and retries when
pricing routes. Provider charges are independent of Clear402 payments.

## Optional Numes route

To offer DeepSeek V4.1 Flash for one Clear Brazil credit per request,
set `CLEAR402_NUMES_API_KEY` in the server's private `.env`. Use
`CLEAR402_MODE=ollama` for live inference. Append this entry under
`rates` in your private rate sheet, keeping the existing
[Clear Brazil credit definition](routes.md#configure-a-rate-sheet).

```yaml
  - provider: numes
    model: "deepseek/deepseek-v4.1-flash:free"
    lightning_sats: null
    prices: {brazil: {price: 1, route_id: brazil-deepseek}}
```

The new route ID keeps existing Mistral links and prepaid sessions intact.
Only Clear Brazil can pay for this offer, including prepaid packs.
The `:free` suffix is part of the upstream model ID. Clear402 still
charges the configured credit price. If the model disappears from the
catalog, the model check fails. There is no fallback to a paid variant.

The gateway sends the system prompt, question and enabled history to
[Numes](https://numes.ai/docs) and its model provider. The chat shows
the provider before payment. Use the exact `numes://` model identity
from terms for the same client checks as OpenRouter. The optional
`CLEAR402_NUMES_MAX_TOKENS` defaults to 384 (range 1–8192).
Run the model checks below before accepting payments.

## Numes BTC billing

Numes bills the gateway in BTC according to usage. Each example route costs one
Clear Brazil Inference Credit per successful call. The
customer needs no bitcoin balance or Numes account.

| Model | Route |
| --- | --- |
| Mistral Small 24B Instruct (2501) | `inference-numes-mistral-24b` |
| Llama 3.1 8B Instruct | `inference-numes-llama-8b` |
| DeepSeek V4.1 Flash (1017) | `inference-numes-deepseek-1017` |

1. Set `CLEAR402_NUMES_BTC_API_KEY` in the private server `.env`. Keep
   `CLEAR402_NUMES_API_KEY` unchanged. The BTC routes check for an active
   BTC inference key before sending a prompt and never fall back to USD.
   `CLEAR402_NUMES_BTC_MAX_TOKENS` defaults to 1024.
2. Copy the three commented `numes-btc` entries from `rates.example.yaml`
   into the active rates list and uncomment them. Reuse the matching
   `inference` credit identity or add it from the example if absent.
3. For [payment with change](api.md), append
   `inference-numes-mistral-24b=1000,inference-numes-llama-8b=1000,inference-numes-deepseek-1017=1000`
   to the comma-separated `CLEAR402_CHANGE_LIMITS`. Preserve existing
   entries and the recovery database. The limit applies to tendered
   credits. The price stays at one.
4. Run the catalogue checks below without `--probe` before enabling traffic.
   A probe sends billable requests.

## Metered rate sheet

Keep a fixed price for a packaged service such as a decision or briefing.
For general inference, add a top-level `metered` list to the YAML file
selected by `CLEAR402_ROUTES`. It works alongside either `credits` and
`rates` or a flat `routes` list. Omit it to keep current behavior.

For example, the Mistral row in `rates.example.yaml` accepts **Clear Brazil**
credits. Append `default:cmu-0021d2d6267eec95=1000` to
`CLEAR402_CHANGE_LIMITS` if absent. The example below uses illustrative
prices and overheads. Validate them before accepting payments.

```yaml
metered:
  - source: "default:cmu-0021d2d6267eec95"
    route_id: usage-mistral-chat
    operation: chat
    input_per_million: 10000
    output_per_million: 40000
    prompt_overhead: 256
    output_limit: 384
    max_tender: 1000
  - source: "default:cmu-0021d2d6267eec95"
    route_id: usage-mistral-code
    operation: coding
    input_per_million: 10000
    output_per_million: 40000
    prompt_overhead: 512
    output_limit: 4096
    max_tender: 1000
```

For **Inference Credits** instead, use `source: inference-mistral` if
that named Mistral route is configured with change. Give each additional
offer a unique route ID. For ordinary rows the source determines the model, provider, mint,
unit and full keyset. Changing the metered rate leaves the source's
fixed price and existing QR, prepaid, Lightning and packaged services intact.

- **Source.** Use the same unique Clear selector as the change configuration.
  Keep the durable receiver, recovery database and change journal. Cashu sats
  and Lightning retain their own payment paths.
- **Price.** By default, use positive whole credit rates per million input and output
  tokens. With the example rates, 1,000 input plus 200 output tokens cost
  18 credits. The gateway adds both costs before rounding up once.
  For whole credits per token, replace both per-million fields with
  `input_per_token: 1` and `output_per_token: 1` (or another pair of integers
  from 1 to 999). Discovery and receipts always use per-million units.
  Without a cache rate, all prompt tokens count at the input rate. The optional `max_tender` defaults
  to the source limit and cannot exceed it or 10,000 credits.
- **Optional cache discount.** Add `cached_input_per_million` to select
  `metered-v2` for a chat or coding row. Use `cached_input_per_token`
  when both other rates use whole tokens. The cached rate must be a whole
  number from zero through the uncached rate. Standard mode budgets for
  a cache miss. Settlement uses the provider's reported cache reads.
  Verify the provider reports them and upgrade receipt validation in
  clients such as Goose and Taskwell before switching a live route.
  Leave the field out to retain the original `metered-v1` offer.
  Saved purchases keep their original rates. Obtain a new quote for any
  unpaid request after changing rates.
- **Output-only pricing.** For a compatible Qwen client, replace the rate
  fields on the metered coding row with the following three fields.
  Keep the remaining route settings unchanged. Both input rates must
  explicitly be zero. The output rate must remain positive.

  ```yaml
  input_per_million: 0
  cached_input_per_million: 0
  output_per_million: 4000000
  ```

  Each output token costs 4 credits. A 267-token reply costs 1,068 credits.
  With a 10,000-credit cap, Standard mode allows at most 2,500 output tokens.
  Pass-through can allow 16,384 while charging at most 10,000 credits.
  The operator covers any excess. Input still counts toward context limits and the
  operator pays any upstream input charges.
- **Capacity.** Set a positive `prompt_overhead` for each model and operation.
  Validate the conservative input estimate against full conversations and
  tool schemas. Test provider usage, output limits and tool support before
  enabling a route. `output_limit` is at most 8,192. Hosted chat and Numes
  coding also respect the corresponding provider's configured token limit.
  OpenRouter metered coding uses the row's output limit independently of
  fixed-price coding.
- **Providers.** OpenRouter, Numes and Numes BTC use their existing separate
  credentials. Ollama needs a compatible `/v1/chat/completions` endpoint
  at `CLEAR402_OLLAMA_URL` that reports usage. The model returned by the
  provider must match the requested upstream ID. If a provider resolves an
  alias, set `response_model` to the exact verified canonical response ID.
  Missing or invalid usage, incomplete output and mismatched models fail
  before payment settlement. The provider may still bill the operator.
- **Discovery.** Restart with the updated file and inspect `/rates`,
  `/v1/models?operation=metered` and `/v1/models?operation=metered-coding`.
  Check an [unpaid quote](api-reference/chat-completions.md#metered-inference)
  before funding. Each client must support the selected model and route.
- **Recovery.** A new rate invalidates unused quotes. Saved purchases retain
  their original terms. To stop new business, leave the row and source in
  place with `paused: true`. This hides the offer and blocks new purchases
  while allowing saved receipts, interrupted settlement and cancellation.
  Keep the original route ID, model, operation, credit identity, receiver
  and change configuration available throughout recovery.

## Retiring DeepSeek

Set `CLEAR402_RETIRE_DEEPSEEK=1` and recreate the gateway to stop new
sales of Numes DeepSeek V4.1 Flash free and Numes BTC Flash 1017, including
their metered routes. Choose an active default first. Keep the original
rate sheet entries, change limits, provider keys, receiver, journal and
metered settings for existing receipts and cancellation. Existing paid
QR orders and prepaid requests can finish on their original model. Keep
the original tab and route for any unused prepaid requests.

For a migration from Numes Decisions, keep the same payment source and
set `CLEAR402_DECISION_MODEL=openrouter://mistralai/mistral-small-3.2-24b-instruct`.
The old decision route accepts saved payment replays. New work uses
`decision-mistral`. Restoring the previous settings reopens sales.

## Mistral Small metered chat through OpenRouter

This optional offer charges **one Inference Credit per output token**.
Both cached and uncached input are free. A reply with 350 completion
tokens costs 350 credits, even if the caller authorized 1,000.

Use the existing OpenRouter Mistral Small 3.2 route named `inference-mistral`
with Clear Brazil Inference Credits and change enabled. Keep its fixed
price and change limit. If starting from scratch, follow the commented
source and credit entries in `rates.example.yaml`, configure
`CLEAR402_OPENROUTER_API_KEY` and add `inference-mistral=10000` to
`CLEAR402_CHANGE_LIMITS`. Append this entry to the existing list or
create the list once.

```yaml
metered:
  - source: inference-mistral
    route_id: metered-openrouter-mistral-small
    model: openrouter://mistralai/mistral-small-3.2-24b-instruct
    operation: chat
    input_per_token: 0
    cached_input_per_token: 0
    output_per_token: 1
    prompt_overhead: 256
    output_limit: 4096
    max_tender: 100000
```

The explicit model selects a separate chat profile. It shares the source
journal and accepts a token worth up to 100,000 credits. The client sets
`max_charge` up to 10,000 per call. At this rate the output limit further
bounds the actual charge to 4,096 credits. This profile uses standard
metering only and leaves `CLEAR402_OPENROUTER_MAX_TOKENS` in effect for
ordinary calls. Keep gateway refresh capacity sufficient for returned change.

Check `/info` for `services.metered`, then verify the model, credit identity
and three rates in its catalogue. Validate provider usage and overhead
before accepting real payments. To stop new quotes while retaining replay,
set `paused: true` on this row and retain the source and recovery data.

## Claude Sonnet 4.6 through OpenRouter

Keep `CLEAR402_OPENROUTER_API_KEY` on the server. Append the following entry
to the existing `metered` list to enable the coding offer. The change-enabled
`inference-mistral` source supplies the Clear Brazil Inference Credit identity
and change journal. OpenRouter receives the conversation and tool results.

```yaml
  - source: inference-mistral
    route_id: metered-openrouter-claude-sonnet-4-6
    model: openrouter://anthropic/claude-sonnet-4.6
    operation: coding
    input_per_million: 300000
    cached_input_per_million: 30000
    output_per_million: 1500000
    prompt_overhead: 256
    output_limit: 16384
    max_tender: 100000
```

For Session API Keys, keep the Qwen3 Coder base offer and session inference
enabled. Confirm that authenticated `GET /v1/models` lists
`openrouter://anthropic/claude-sonnet-4.6`. Select that model in Goose
using the existing Clear402 provider and an Inference Credit session.
Goose can keep its existing thinking effort, including **Medium**.
Clear402 accepts recognized effort settings and automatically requests
[standard generation without extended thinking](https://openrouter.ai/docs/cookbook/evaluate-and-optimize/model-migrations/claude-4-6).
Changing only this preference on a retry with the same idempotency key
preserves the original purchase. Clear402 streams the answer or structured
tool calls after settlement.

The example charges 300,000 credits per million uncached input tokens,
30,000 per million reported cache reads and 1,500,000 per million output
tokens. Clear402 rounds the combined charge up once per call. For example,
1,000 input tokens including 600 cached, plus 200 output tokens, cost
438 credits. The cache discount depends on reported usage.

Claude allows **600 seconds** for each OpenRouter inference. Set Nginx
`proxy_read_timeout 690s` for the shared Session API Key inference location
and the direct `metered-openrouter-claude-sonnet-4-6` route. The extra
90 seconds allow for queueing and settlement. Clients with shorter timeouts
may disconnect first. Other models keep their own inference timeouts.

Claude defaults to **10,000 credits per call**. To allow larger document
reviews, add `max_charge_limit: 25000` to the Claude row. The setting accepts
whole credits from 1 to 100,000. It applies to new Claude quotes and session
calls. Other models keep their own ceilings. The available session balance
and any lower client spending limit still apply.

For Claude sessions, Clear402 counts the full request locally, including tools
and their results. The bundled Qwen tokenizer provides an approximation.
Clear402 adds 50% to that count, uses at least half the UTF-8 byte count
and caps the estimate at one token per byte. It then adds the configured
prompt overhead. If the tokenizer fails, or a client requests a direct Credit
Key quote, Clear402 uses the original byte estimate plus overhead.

Clear402 budgets input at the uncached rate and allows up to 16,384 output
tokens within the remaining budget. Settlement uses validated provider usage.
If input alone leaves no room for an answer at the configured ceiling,
a fully funded session receives `call_limit_exceeded` before any charge.
Shorten the document or conversation, or review the Claude ceiling.

Set `paused: true` on the row to stop new calls while keeping recovery
available. Preserve the source, change secret and receipt database.

## Qwen3 Coder 480B through OpenRouter

This optional coding profile uses Clear Brazil Inference Credits. Append this
entry to the existing `metered` list. Omit it to leave the pilot off.
Use a named change-enabled Inference Credit source already on your server.

```yaml
metered:
  - source: inference-mistral
    route_id: metered-openrouter-qwen3-coder
    model: openrouter://qwen/qwen3-coder
    operation: coding
    input_per_token: 1
    output_per_token: 1
    prompt_overhead: 256
    output_limit: 16384
    max_tender: 100000
    pass_through: false
```

This profile is an exception to the ordinary row limits. The source supplies
the mint, unit, keyset and change journal. Qwen has a separate coding offer
and uses the server's `CLEAR402_OPENROUTER_API_KEY`. The source keeps its
existing model, pricing and tender limit. Qwen has no fixed-price fallback.

Keep Inference Credit refresh available up to 100,000 credits. Allow 384 KiB
on the chat endpoint and include the Qwen route in any coding timeout map.
Check the unpaid offer and validate the 256-token overhead and provider
usage before accepting live payments. A turn with 3,578 input and 4,256
output tokens costs 7,834 credits. A 62,294-credit tender returns 54,460.

The operator can enable `pass_through: true` to allow callers to request
a full 16,384-token reply even when their ceiling is lower. The operator
covers any excess, including for callers who choose very small ceilings.
The maximum charge stays at 10,000 credits per call. To stop new purchases
while retaining replay and cancellation, leave the row in place with
`paused: true` and retain the journal, credentials and settlement secret.

## Metered DeepSeek pilot

Existing DeepSeek settings work alongside the YAML list. Leave `CLEAR402_METERED_RATES` empty to skip the legacy pilot. The separate
[019 API](api-reference/chat-completions.md#metered-inference) needs the
Numes BTC DeepSeek 1017 source above, its Clear Brazil Inference Credit
identity, a durable receiver and change enabled for that source. Keep
the fixed route and its change limit configured.

The [live OakGate trial](milestone-019.md) used
`CLEAR402_METERED_RATES=1000,4000,256` with a 1,024-token output ceiling.
Revalidate the overhead for your model and conversation limits.

For an isolated test, `CLEAR402_METERED_RATES=1000,4000,2000` means 1,000
input credits per million, 4,000 output credits per million and 2,000
tokens of prompt overhead. These are **fixture values**. Choose positive
integer rates and verify the overhead bound before enabling real traffic.
It must cover all template and provider overhead beyond one token per UTF-8
content byte across supported histories. Verify the provider returns the
exact model ID, consistent prompt and completion counts and respects
`max_tokens`. Leave the setting empty if those conditions are uncertain.
The pilot rejects responses outside the bound. A failed upstream call
can still cost the operator BTC.

For [metered coding](api-reference/chat-completions.md#metered-coding-conversations),
leave `CLEAR402_METERED_CODING_OVERHEAD` blank until independently verified.
Set it to a positive integer after checking tool schemas, system messages
and long tool histories. The input bound counts one token per UTF-8 byte
of the canonical coding payload excluding `max_charge`, plus this overhead.
The text overhead alone does not establish a safe value. By default, coding uses the
same metered rates and `CLEAR402_NUMES_BTC_MAX_TOKENS`. Check that proxy
and client timeouts allow for the 180-second upstream wait on the new
route. Test unpaid quotes before funding. Clearing both coding settings
stops new quotes while existing saved calls can recover with metering enabled.

Enabling the feature creates an additive `metered_receipts` table in
the existing SQLite receipt database. Back up the database, encrypted
split journal and receiver credentials together. Use one gateway worker.
Keep the pilot enabled through the recovery window before switching off.
Disabling hides the offer and pauses metered recovery. Restore the same
receiver, database, journal and source to resume. Accepted calls retain
their original rates, limits and usage when the configured rates change.

### Whole-credit coding experiment

Keep the existing text settings and the verified 256-token coding overhead.
The optional example below prices metered coding at 100 times the original
rates. The three numbers set input credits per million, output credits per
million and the maximum tender. They leave fixed-price and text offers intact.

```dotenv
CLEAR402_METERED_CODING_RATES=100000,400000,10000
CLEAR402_INFERENCE_REFRESH_MAX=10000
```

Enable the Inference Credit refresh route first. Check its `max_refresh_amount`
in `/info` and the coding offer in `/v1/models?operation=metered-coding`
before funding. A 10,000-credit tender can have a smaller per-call ceiling.
The [Goose receipts](milestone-019.md) would cost 106 and 109 credits under
these rates. This is a calculation using previous usage.

### One credit per token with Goose

For the existing DeepSeek Flash 1017 coding pilot, set both limits together.

```dotenv
CLEAR402_METERED_CODING_RATES=1000000,1000000,100000
CLEAR402_METERED_CODING_MAX_TOKENS=16384
CLEAR402_INFERENCE_REFRESH_MAX=100000
```

This dedicated pilot accepts up to 100,000 Inference Credits while enforcing
a 10,000-credit maximum per call. Goose can set a lower ceiling with
`GOOSE_CLEAR402_MAX_CHARGE`. With an 80,000-credit token and a 4,000-credit
ceiling, a charge of 895 returns 79,105 credits. A pending call reserves
the entire token. Keep refresh enabled for outstanding change.
Use a Goose build that accepts this rate pair. At these rates 842 prompt
tokens plus 53 completion tokens cost 895 credits. A 10,000-credit token
returns 9,105 in change. This example was tested with synthetic credits.
The conservative quote counts serialized input bytes plus 256 for overhead.
In conservative mode a 10,000-credit ceiling leaves room for 5,648 input bytes with 4,096 output
tokens. Larger inputs reduce the allowed output. The coding override accepts
1,024, 4,096, 8,192 or 16,384 and defaults to the shared Numes BTC limit when blank.
Other models and text routes retain their limits. Upgrade Goose before
switching offers. Saved payments keep their original quoted limits.

Finish outstanding quotes before repricing. Unaccepted quotes need a new
challenge after a rate change. To roll back pricing, clear only
`CLEAR402_METERED_CODING_RATES`. Keep the larger refresh limit while
large tokens or interrupted refreshes still need it. Lowering the tender
limit can prevent spending a large remaining token on a new request.

### Optional DeepSeek pass-through pilot

Set `CLEAR402_METERED_CODING_PASSTHROUGH=1` to let clients explicitly
[request pass-through](api-reference/chat-completions.md#pass-through-coding).
The default is off. This switch applies only to the dedicated DeepSeek
Flash 1017 coding route through Numes BTC. Standard quotes keep their
existing byte estimate and signed terms.

**The operator pays for overruns.** Any caller can request a small
ceiling, even one credit, while using a long prompt and up to 16,384 output
tokens. The buyer’s ceiling does not limit your BTC bill. Monitor upstream
spending and apply appropriate provider and deployment limits. No new
aggregate BTC spending limit is imposed by this switch.

To stop new pass-through work, set the switch to `0` and restart the
service. Keep metered coding, the database and settlement journal in place.
Previously recorded answers can still settle or replay under their saved terms.
An unused pass-through quote cannot begin a new inference after disablement.

Numes BTC returned exactly 8,192 and 16,384 output tokens in two synthetic
DeepSeek Flash 1017 probes, taking 20.5 and 38.5 seconds respectively.
Both requests deliberately ran until the length cutoff. These observations
verify capacity for the requested lengths. They do not guarantee latency
or a complete answer. The 180-second upstream timeout and 65,536-character
validation limit remain in effect. A truncated answer still fails validation.

### Larger DeepSeek coding sessions

Set `CLEAR402_METERED_CODING_CONTEXT=1` to advertise extended history on
the dedicated Numes BTC coding route. The default is off. First configure
the proxy for a 384 KiB request body on the chat completions endpoint
(`client_max_body_size 384k` in Nginx). Keep the existing timeouts, access
controls and rate limits. Clear402 still applies 96 KiB to other routes.
Keep the larger proxy allowance during rollback so saved payments can replay.

Check the unpaid `/v1/models?operation=metered-coding` offer for
`max_chars=262144`, `max_bytes=393216` and `sealed_tool_context=true`
inside `coding`. Schedule changes between purchases because changing the
offer invalidates unused quotes. Recorded payments retain their original
terms. Keep the existing change secret stable for quotes and encrypted
continuations. Turning the flag off stops new extended quotes.

Goose requests encrypted tool continuity only in pass-through mode. Earlier
tool reasoning can increase upstream input costs. The buyer's ceiling still
applies. Failure logs contain bounded usage counters and known finish
reasons when available. Missing usage does not establish a zero charge.

## Check the model

For routes using the default provider, start Ollama separately and install the model with `ollama pull gemma3:1b`.
Docker Desktop uses `http://host.docker.internal:11434` by default. On Linux
a host service bound only to loopback may be unreachable from the bridge.
Use a trusted private endpoint reachable by the container and set
`CLEAR402_OLLAMA_URL` accordingly. Avoid exposing Ollama to the public internet.

Review [the configured route](routes.md) before accepting payments.

```sh
docker compose config --quiet
docker compose build
docker compose run --rm --no-deps clear402 test -r /run/secrets/receiver
docker compose run --rm --no-deps clear402 python -m clear402.check_models
docker compose up -d --wait
curl -fsS http://127.0.0.1:3341/health
curl -fsS http://127.0.0.1:3341/api/terms
```

Open [Agent chat](http://127.0.0.1:3341/). Sending a question requests
a quote. Confirming payment spends the supplied Mint Notes. Health covers
the gateway process and local initialization. Test external dependencies
separately before accepting value.

## OakGate QR checkout

QR checkout is optional and off by default. Use one gateway process,
the persistent receipts volume and a dedicated receiver. Its home relay
must be a public inbox reachable by both OakGate and Clear402. The request
advertises that relay and the receiver’s public key. Use a trusted WSS relay
and HTTPS for the chat. Use a Clear route with zero input fees and a current
keyset that matches the payer’s credits. The QR specifies the mint, unit
and amount. The gateway also checks the full keyset on receipt.

1. Set `CLEAR402_QR=1` in `.env`. Keep the existing receiver key and routes.
2. Run `docker compose up -d --build clear402`. Verify `"qr": true` in
   `GET /api/terms`. Preview mode does not offer QR checkout.
3. Choose a funded credit type and ask a short question. Check the price,
   then choose **Pay with OakGate · Show QR**. In OakGate Wallet, scan the
   code, check the mint and amount, and approve once. Both live inference and
   paid-stub modes spend real credits. Paid-stub returns a scripted reply.
4. Watch for the answer in the same tab. Confirm one receipt in Acorn.
   Reloading that tab during checkout resumes the same request. Closing
   the checkout discards browser access and cannot cancel an in-flight payment.

The code displays for five minutes. The gateway checks for delayed delivery
for two more minutes. A saved image may still be payable later. If you paid
and see an expiry or review message, **do not pay again**. Give the operator
the payment reference. Compare it with the Acorn inbox, receipt and incoming
journal entry before taking action. Late, duplicate and mismatched payments
require manual reconciliation. There is no automatic refund.

Rate-limit checkout creation at the proxy. Keep the checkout header and
request bodies out of logs. The gateway limits active orders to 64 and stores
encrypted pending questions and completed answers in the receipts database.
Keep the same receiver key and back up the database. Finish pending orders
before changing routes, changing modes or disabling QR. Setting
`CLEAR402_QR=0` and recreating the service stops QR processing.

## Lightning checkout

Set `CLEAR402_LIGHTNING=1` in the service’s `.env` and run
`./refresh-app.sh` on an existing deployment. Keep `CLEAR402_QR=1` to offer
OakGate Clear QR alongside Lightning. The two switches are independent.
Verify each quoted `lightning_sats` in `GET /api/terms`. Preview mode accepts
no payments. Both live inference and paid-stub modes collect real sats.

Lightning defaults to 21 sats per request. Set `lightning_sats: null` to disable Lightning for a model. Set `lightning_sats` consistently across all credit entries for a model to change it. The gateway
requests a Bitcoin mainnet BOLT11 invoice from `https://mint.safebox.dev`
only after the user chooses Lightning. It checks the amount and expiry,
shows the invoice for up to five minutes and continues checking the mint
through invoice expiry plus a two-minute grace period. Refreshing the same
tab recovers the order. Closing the tab cannot cancel an invoice.

The existing receiving Acorn claims the paid quote as sat-denominated
Cashu proofs. The gateway checks the matching incoming wallet credit before
running the question, even with early replies enabled. The Clear admin
balances cover CMUs only. Check sats in the receiving Acorn.

The gateway creates the Lightning quote table automatically. Preserve the
receipts database, receiver key and relay. Use one process and rate-limit
`POST /api/qr/lightning` at the proxy. Keep payment headers, quote IDs and
invoices out of logs. Finish open orders before disabling the feature.
If payment was sent but the answer is missing, keep the reference and
reconcile the mint quote and wallet history before paying again.

## Prepaid balances

Live inference with a persistent receiver and receipts database supports
prepayment. Existing QR switches control which QR methods are available.
Preview and scripted replies do not offer prepaid requests. Preserve
`X-Clear402-Pass` through the proxy and exclude it from logs. Rate-limit
purchase and inference endpoints and run one gateway process.

The gateway creates two SQLite tables at startup. Each confirmed payment
adds one grant. Each encrypted answer saved against a prepaid request
consumes one unit. A model interruption before saving may require a new
generation on retry. The browser has no account or recovery code for a lost
tab. The server retains its ledger, so back it up with the receiver key.
Changing route terms can strand balances. Keep purchased routes available
and finish pending payments before rollback.

## Conversation limits

`CLEAR402_HISTORY_TURNS` sets the maximum number of prior exchanges with
either provider. Choose 0 to disable memory, or 1 through 8 to enable it.
The default is 4. Prior text is also limited to 6,000 characters. The
browser drops older exchanges first and shortens an oversized latest
answer for context. Allow JSON request bodies up to 96 KiB at the proxy
for escaped Unicode. Keep request bodies out of logs. The original
payment token and question limits still apply.

No database migration is needed. Finish outstanding checkouts before
rolling back to a gateway that only understands single-question prompts.

## Early chat replies

Set `CLEAR402_EARLY_REPLY=1` in the deployment's `.env` and recreate
the service to release pasted-token chat answers after one mint state check and
generation. Confirm `early_reply` on `/health`. The default is 0.
The operator bears the loss if a proof is invalid or spent elsewhere.
The spent list cannot confirm ownership or authenticity. Limit access and
request rates on public deployments. Set the flag back to 0 and recreate
to wait for payment again. Existing jobs will continue to settle.

The single worker stores encrypted tokens in the receipts database using
a key derived from the existing receiver secret. Preserve both across
restarts. Successful jobs clear the encrypted payload. Saved answers and
proof fingerprints remain for retry and reuse checks. After five failed
attempts the worker marks a job for manual review. Check counts locally.

```sh
docker compose exec -T clear402 python -c '
import os, sqlite3
db = sqlite3.connect(os.environ["CLEAR402_DB"])
print(db.execute("SELECT state, count(*) FROM settlement_jobs GROUP BY state").fetchall())'
```

Reconcile jobs marked `review` with the Acorn receipt journal and mint
before attempting recovery. Do not remove the volume or solicit a second
payment for an uncertain receipt. To test without live funds, run
`CLEAR402_EARLY_REPLY=1 poetry run python demo.py --check`
in the local demo environment.

## Refresh the gateway

For an existing deployment, use the same checkout and deployment settings
as the initial launch. The script requires Git, Python 3 and Docker Compose
with support for `up --wait --wait-timeout`. Finish any pending payments
before the brief restart.

```sh
./refresh-app.sh
```

The script checks for tracked edits, discovers the existing Compose project
and files, pulls using `git pull --ff-only` and checks the payment mode and
receipt mount. It builds before recreating only Clear402. It supports the
standalone preview, regular Compose and Beelink storage override. Use
`./refresh-app.sh --timeout 240` to increase the default 120-second health
wait. The timeout excludes the image build.

Use Compose explicitly for first startup or a deliberate change of mode or
storage. A failed health check prints container status. Review logs privately
and verify `/health` and `/api/terms` before resuming payments.

## Operate and recover

Stop with `docker compose down`. Keep the named receipts volume. Removing
volumes loses retry history. Before upgrading, stop the service and back up
the volume, settings and wallet recovery material securely. Preserve relay
state as well. Use the same Compose project name when restoring. Rebuild
with `docker compose up -d --build --wait`.

The first startup binds the database to the receiving wallet's public key.
For an existing unbound database, verify the wallet manually before upgrading.
If the binding fails, restore the matching wallet and database together.
Never start two gateways against the same wallet.

The database contains model answers, which may reveal prompts. Restrict
access to backups and logs. For remote access, terminate TLS at a trusted
proxy, suppress bearer headers and request bodies in logs, and apply access
and rate limits. This single-process pilot has no built-in user accounts.

## Documentation releases

Install `requirements-docs.txt` and run `mkdocs build --strict` locally.
Select **Settings → Pages → Source → GitHub Actions** once. Pull requests
build the site for review. Pushes to main publish the static site and run
a separate container check. Runtime wallet credentials stay on the Docker
host. GitHub Pages serves documentation only.

## Private Ollama chat on Boumster

Set `CLEAR402_BOUMSTER_OLLAMA_URL` to the private Ollama origin reachable
from the gateway container. Restrict access to the gateway host. Keep
`CLEAR402_OLLAMA_URL` for the existing models. A Boumster outage never
redirects a prompt to a different provider.

Append these entries to the existing `metered` list. They reuse the
`inference-mistral` Inference Credit identity and change journal. Only
Boumster runs these requests. Input and cached input are free. The 3B
model costs one Inference Credit per output token. The 7B model costs
one credit per two output tokens, rounded up once per answer. For example,
71 output tokens cost 36 credits. A full 2,048-token reply costs 1,024 credits.

```yaml
  - source: inference-mistral
    route_id: metered-boumster-qwen25-coder-3b
    backend: boumster
    model: qwen2.5-coder:3b
    operation: chat
    input_per_token: 0
    cached_input_per_token: 0
    output_per_token: 1
    prompt_overhead: 256
    output_limit: 512
    max_tender: 100000
  - source: inference-mistral
    route_id: metered-boumster-qwen25-coder-7b
    backend: boumster
    model: qwen2.5-coder:7b
    operation: chat
    input_per_million: 0
    cached_input_per_million: 0
    output_per_million: 500000
    prompt_overhead: 256
    output_limit: 2048
    max_tender: 100000
```

Discover both models through `/info` and `/v1/models?operation=metered`.
Use the advertised route ID and model with the metered chat endpoint.
These models support conversation only. The gateway reserves 256 tokens
for template overhead and counts UTF-8 message bytes conservatively against
the configured context. Set Ollama’s `OLLAMA_CONTEXT_LENGTH=8192` and
verify the running 7B model uses that context before enabling its 2,048-token
output profile. The 3B route retains its 2,048-token context budget and
512-token output limit. The gateway lowers each answer limit as needed
and rejects requests with no room for an answer before payment.

To stop new purchases while retaining recovery, keep the route and origin
configured and set `paused: true` on its row.

### Boumster availability

With an active Boumster offer, Clear402 checks the private Ollama
`GET /api/tags` inventory at startup and 15 seconds after each check.
Each check has a three-second timeout. One background task checks all
configured Boumster models without loading them or generating text.

Refresh **Services** to see the latest result. **Checking** means the first
probe is pending. **Online** means Ollama listed that exact model tag.
**Offline** means the tag was missing or inventory could not be verified.
A successful check restores the matching offers automatically. The check
cannot guarantee GPU capacity or completion of an individual answer.

While a model is unavailable, Clear402 omits it from the metered catalogues,
active offer counts and rates. A new request for its route receives HTTP 502
with `provider_unavailable`. The gateway stays healthy. Saved receipts can
still be replayed and verified cancellation remains available. If a client
already submitted payment, use its existing recovery or cancellation flow
before reusing the funds.

An outage can occur between probes. Monitored connections have three seconds
to connect. The existing 180-second total inference timeout still applies
to a connected request. To restore static discovery, set
`CLEAR402_BOUMSTER_MONITOR=0` and recreate the gateway container.

### Boumster Qwen3 8B coding

Use the private `CLEAR402_BOUMSTER_OLLAMA_URL` backend with `qwen3:8b` installed and an 8,192-token context. Add this entry under `metered` in the rate sheet. The source supplies the existing Inference Credit payment identity. The request goes to Ollama.

```yaml
metered:
  - source: inference-mistral
    route_id: metered-boumster-qwen3-8b-coding
    backend: boumster
    model: qwen3:8b
    operation: coding
    input_per_million: 0
    cached_input_per_million: 0
    output_per_million: 500000
    prompt_overhead: 256
    output_limit: 4096
    max_tender: 100000
```

Discover the offer through `/v1/models?operation=metered-coding`. Clear402 sets `reasoning_effort=none` upstream and returns structured tool calls for the client to approve and execute. Use standard mode and a compact tool list. Direct Credit Key requests count canonical request bytes plus 256. Session API Key requests use the Qwen3 tokenizer plus the same margin. Clear402 checks the 8,192-token window and reserves room for the answer before accepting payment. Start a fresh session if history no longer fits.

Input and cached input are free. Each answer costs one credit per two output tokens, rounded up, with two supported profiles selected by `output_limit` for this model.

| Output tokens | Maximum credits per call | Inference timeout |
| ---: | ---: | ---: |
| 2,048 | 1,024 | 180 seconds |
| 4,096 | 2,048 | 480 seconds |

For the larger profile, use a 570-second Nginx read timeout for direct requests to this route. Keep the shared Session API Key timeout at 690 seconds when Claude is enabled. Allow client time for queueing and settlement. The timeout and credit ceiling follow the profile in Clear402 code. Other providers retain their own limits. A smaller spending ceiling reduces the answer limit. For recovery, retain the same route and set `paused: true` to stop new purchases while preserving existing receipts.

## Direct Google Gemini for Goose

This optional offer sends conversations and tool results directly to Google.
Review [Google's pricing and data use](https://ai.google.dev/gemini-api/docs/pricing)
before enabling it. Google may use free-tier content to improve its products.
Use synthetic tasks for free-tier trials. A paid Google project can incur charges.
Clear402 still charges Inference Credits independently of Google's pricing.

Set `CLEAR402_GEMINI_API_KEY` in the private server environment. Keep the existing
`inference-mistral` credit source with change enabled. Append this entry to the
`metered` list. The source supplies the Clear Brazil credit identity and change
journal. Only Google receives the inference request.

```yaml
  - source: inference-mistral
    route_id: metered-gemini-3-1-flash-lite
    model: gemini://gemini-3.1-flash-lite
    operation: coding
    input_per_million: 0
    cached_input_per_million: 0
    output_per_million: 1000000
    prompt_overhead: 256
    output_limit: 8192
    max_tender: 100000
```

With session inference enabled, retain the Qwen3 Coder base offer.
Select `gemini://gemini-3.1-flash-lite` in the existing OpenAI-compatible
Goose provider using your Session API Key. Check the Sessions page or
authenticated `GET /v1/models` for availability. Each completed call costs
one credit per reported completion token. The answer limit is the smallest
of 8,192 tokens, the requested output and the available credits. Clear402
delivers the stream after settlement. Google quota failures do not trigger
a fallback to another provider.

Clear402 stores encrypted Google tool signatures in `gemini_tool_context`
in the receipts database together with the corresponding purchase. Preserve
the database and existing change secret across restarts. The client must
return the original tool-call IDs and arguments. Start a new conversation
when switching providers with tool history. Keep the route configured
with `paused: true` to stop new calls while allowing recovery.

## OakGate top-ups and session balances

With Inference Credit refresh and all compatible session offers configured
for 100,000 credits, each OakGate QR payment or pasted Credit Key can add up
to **100,000 Inference Credits**. A session with 75 credits can receive a
full top-up and hold 100,075. Repeated deposits have no separate business
limit on the balance. Clear consolidates the balance into one token, so
the mint's technical maximum of 2,147,483,647 credits still applies.
The page checks available room before requesting payment.

The session reserves the full token during settlement. Each model's spending
ceiling still applies to the charge. Public Credit Key tender limits, smaller
configured funding limits and other credit identities keep their existing limits.

## Optional Recraft V4 vector images

Clear402 can sell one native SVG through Cheaper Inference to a Session API Key
funded with Clear Brazil Inference Credits. The pilot is disabled by default.
With session inference, Inference Credit change support and
`CLEAR402_CHEAPERINFERENCE_API_KEY` configured, set both values to enable it.

```dotenv
CLEAR402_SESSION_RECRAFT_OUTPUT_PER_MILLION=100000
CLEAR402_SESSION_RECRAFT_MAX_CHARGE=1000
```

The pilot requires at least 1,000 available credits before ordering. Clear402
counts the exact UTF-8 SVG text, including whitespace and provenance metadata,
with its pinned Qwen3 tokenizer and no added special tokens. The offer includes
the tokenizer SHA-256 digest. Base64 transport encoding and prompt text are free.
Cheaper Inference billed the pilot per image and reported zero inference tokens.
The delivered file provides the measurable unit for the customer price.

At this rate, divide the SVG token count by ten, round up once to a whole
credit and cap the result at 1,000. The test SVG contained 7,611 tokens and
would cost **762 credits**. Any file with 10,000 or more tokens costs 1,000.
A short file can earn fewer credits than the provider needs to cover its cost.

1. Find the offer under `services.vectors` in `GET /info`. With the session
   bearer key, request `GET /v1/images/models?format=svg`. The default
   catalogue stays dedicated to PNG clients.
2. Send the returned `model` (`cheaperinference://recraft-v4`), `rate_version`
   and a `prompt` of up to 1,500 characters to `POST /v1/images/generations`
   with the same bearer key and a fresh `Idempotency-Key`.
3. Decode `data[0].b64_json` as an SVG file. Check `receipt.usage.svg_tokens`
   and `receipt.charged`. Save the original bytes to preserve provenance.
   Repeat the identical request with the same idempotency key to retrieve
   the result within 24 hours.

The pilot accepts the observed 1024 × 1024 path-based SVG profile up to
512 KiB. Raster images, scripts, external references and unsupported markup
fail validation before settlement. Clear both settings to pause new SVG
orders. Keep sessions and their recovery configuration enabled so staged
purchases can settle at their original rates.
