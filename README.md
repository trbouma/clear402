# Clear402

Clear402 is a Mainstay family HTTP 402 pilot for prepaid AI services.

- **Direct payment.** A payment-aware client presents a **Credit Key** and saves any change as a replacement Credit Key.
- **Funded session.** Paste a **Prepaid Key** into a compatible client’s API key field. Its technical name is **Proof-Backed API Key (PBAK)**. Clear402 holds the proofs and keeps change in the session. The funder keeps the separate **Recovery Key** to resolve pending purchases, close the session and collect unused credits.

[Concepts and Terminology](website/concepts.md) · [API access methods](website/api-reference/overview.md)

## Payment options

Clear402 accepts Lightning and Clear Mint Notes through a dedicated Safebox-Acorn
receiving wallet. The Chat Completions API also supports opt-in
[Cashu sat payments with change](website/api.md#cashu-sats-with-change). The gateway needs no mint secrets or treasury credentials.

## Project milestones

[035 · Delegated Prepaid Keys and Hierarchical Purchasing Power](docs/035-delegated-prepaid-keys-and-hierarchical-purchasing-power.md) — [How could an agent share its budget?](website/milestone-035.md) A proposal for giving each worker a spending allowance while the funder keeps sole withdrawal authority.

[034 · Proof-Backed API Keys (PBAK)](docs/034-proof-backed-api-keys.md) — [Which key should you give an agent?](website/milestone-034.md) Learn how a Credit Key funds a session, a Prepaid Key spends from it and a Recovery Key lets the funder collect the remainder.

[033 · The Economics of Inference Failure, Retries and Settlement Risk](docs/033-the-economics-of-inference-failure-retries-and-settlement-risk.md) — [Who pays when the answer never arrives?](website/milestone-033.md) Compare 17 Clear402 settlements with OpenRouter’s bill for three attempts to create one PDF.

[032 · Prepaid Generative Media](docs/032-prepaid-generative-media.md) — [One Prepaid Key for chat and images](website/milestone-032.md). In Goose Desktop, Claude Sonnet 4.6 used [Clear402 Images](extensions/goose-images/README.md) to generate a winter poster with GPT Image 2 for 4,900 Inference Credits. The illustration opened in macOS Preview.

[031 · Token Estimation and Context Management](docs/031-token-estimation-and-context-management.md) — [Why did a short request almost fill the model’s context window?](website/milestone-031.md) Follow the Retro Digital Clock request and see how providers could choose a counting method for each model.

[030 · The Economics of Successful Task Completion](docs/030-the-economics-of-successful-task-completion.md) — [Compare five Pomodoro timers](website/milestone-030.md). All 27 calls settled. Qwen4 passed the core checks for $0.001422 in upstream fees. See how changing its rate affects what a credit buys.

[029 · Ecash-Backed Ephemeral API Sessions](docs/029-ecash-backed-ephemeral-api-sessions.md) — [Switch models and providers on one prepaid balance](website/milestone-029.md). Unmodified Goose Desktop used the same Prepaid Key to switch from Google’s Gemini 3.1 Flash-Lite to self-hosted Qwen3 8B and spend the remaining credits through Clear402.

In a separate private live test, unmodified Goose 1.64.0 kept the same Prepaid Key through an OakGate QR top-up. Four Qwen3 Coder calls through OpenRouter cost 19 of 200 Inference Credits. OakGate received 181 back.

[028 · Prepaid Intelligence: What We’ve Accomplished and What We’ve Learned](docs/028-prepaid-intelligence-what-weve-accomplished-and-what-weve-learned.md) — [Start with the countdown timer](website/milestone-028.md). See how models, tools and payments fit together, what we tested with SmartThing, Taskwell and Goose, and what remains open.

[027 · Self-Hosted Prepaid Intelligence](docs/027-self-hosted-prepaid-intelligence.md) — [How Goose built a countdown timer](website/milestone-027.md). Qwen3 8B ran on Boumster. Goose paid **184 Inference Credits** through Clear402 and kept **379** in change.

[026 · Automatic Model and Rate Discovery](docs/026-automatic-model-and-rate-discovery.md) — [Follow one Credit Key across two coding models](website/milestone-026.md). Goose paid one credit for Mistral Small and used the change to buy a metered Qwen3 Coder answer for 210 credits. It kept **761 credits**.

[025 · Credit Keys and Prepaid Intelligence](docs/025-credit-keys-and-prepaid-intelligence.md) — **An API Key grants access. A Credit Key carries value.** [Follow a purchase](website/milestone-025.md) from a prepaid allowance to an answer and a replacement Credit Key holding the change.

**Prepaid intelligence in Goose.** The Clear402 provider holds a Cashu bearer token in place of a provider API key. It pays for each answer, verifies settlement and saves any change for the next turn. Goose keeps its usual planning and tool loop. The same payment pattern works for [fixed and metered offers](website/deployment.md#metered-rate-sheet).

[024 · The Economics of Prepaid Intelligence](docs/024-the-economics-of-prepaid-intelligence.md) — [Compare the operator’s bill with 52 Clear402 settlements](website/milestone-024.md). OpenRouter charged $0.0860436 for the Qwen calls. Goose and Taskwell spent 387,450 Inference Credits under the rates in effect at the time.

[023 · The Complete Lifecycle of a Funded Agent](docs/023-the-complete-lifecycle-of-a-funded-agent.md) — [Follow Goose through two 100,000-credit allowances](website/milestone-023.md), live replenishment in the same session and 23 paid calls. See how accumulated context affected the second round and how Goose built [The Curious Corner](website/milestone-023.md#the-curious-corner) for 11,200 Inference Credits with output-only pricing. Follow the [Bech32m cash-out of the remaining 88,800 credits to OakGate](website/milestone-023.md#taking-the-change-home).

[022 · Funded Subagents and the Distribution of Purchasing Power](docs/022-funded-subagents-and-the-distribution-of-purchasing-power.md) — [How a parent agent could fund a team](website/milestone-022.md) with individual allowances and collect the unused credits.

[021 · Clear402 as a Reference Implementation for Inference Providers](docs/021-clear402-as-a-reference-implementation-for-inference-providers.md) — [How the pilot sells prepaid intelligence](website/milestone-021.md) using local models, dollar-funded inference and bitcoin-funded inference. [Compare three prices for the same Qwen answer](website/milestone-021.md#what-should-a-repeat-customer-pay).

[020 · Economic Awareness in Funded Agent Harnesses](docs/020-economic-awareness-in-funded-agent-harnesses.md) — [What can an agent afford, and what should it do next?](website/milestone-020.md) Give the agent a token. Let it do its work. Give it back the change. The API-first goal is the simplicity of an API key with immediate economic feedback. Economic awareness is optional. In standard mode, Goose used Mistral Small through OpenRouter to generate a Bitcoin savings calculator for one Inference Credit.

[019 · Metered Inference and Usage-Based Settlement](docs/019-metered-inference-and-usage-based-settlement.md) — [Goose fixed a scoring bug for 4 of its 7 Inference Credits](website/milestone-019.md) using DeepSeek V4.1 Flash 1017 through Numes BTC. A separate OakGate purchase cost 2 credits and returned 8 in change.

[018 · Funded Software Development](docs/018-funded-software-development.md) — [Goose built Memory Match for three Inference Credits](website/milestone-018.md). The live CLI test reconciled three paid model calls and seven credits in change.

[017 · An Allowance for AI](docs/017-an-allowance-for-ai.md) — [A nephew builds his first game on a Mac mini](website/milestone-017.md). A family could give a compatible coding assistant a prepaid budget and top it up when needed.

[016 · Clear402 Funding Gateway](docs/016-clear402-funding-gateway.md) — [Follow a 100-credit Taskwell top-up](website/milestone-016.md). The opt-in gateway supports multiple Clear mints and credit types for [funding quotes, claims, token refresh, splitting and proof status](website/api-reference/funding.md).

[015 · Enabling Funded Agents in Third-Party Harnesses](docs/015-enabling-funded-agents-in-third-party-harnesses.md) — [Send a prepaid token and keep the change](website/milestone-015.md). Taskwell validates direct payment. MCP is an optional compatibility proposal for existing harnesses.

[014 · Offering Prepaid Intelligence as an inference provider](docs/014-provider-integration.md) — How an inference provider or neocloud could sell prepaid answers alongside metered API access. [Read the product overview](website/provider-guide.md).

[Policy brief · From one account to none](website/policy-briefs/accountless-inference.md) — Could portable payments remove the need to register with an inference provider or broker?

[013 · Intelligence Credits and Pay-Per-Use Intelligence Services](docs/013-intelligence-credits-and-pay-per-use-intelligence-services.md) — A proposed credit program for purchasing daily briefings and specialist assessments from participating providers. [Explore a 300-credit allowance](website/milestone-013.md).

[012 · Pay-Per-Briefing Intelligence Services](docs/012-pay-per-briefing-intelligence-services.md) — The [opt-in World Brief pilot](website/api-reference/briefings.md) uses RSS and Mistral Small. Pay on `/briefings` with Clear tokens or OakGate QR. [Follow SmartThing’s scheduled and on-demand purchases](website/milestone-012.md).

The optional [GDELT edition](website/api-reference/briefings.md#world-brief-gdelt-edition)
summarizes recent headlines with free-tier NVIDIA Nemotron through OpenRouter.
It costs one credit and has a separate offer and recovery path. Enable it
alongside World Brief with `CLEAR402_BRIEFING_GDELT=1`.


[011 · Pay-Per-Decision Inference Services](docs/011-pay-per-decision-inference-services.md) — The [decision API](website/api-reference/decisions.md) handled a live DeepSeek assessment through Numes. One Clear Brazil Inference Credit paid for the decision and one returned to OakGate.

[010 · The OakGate to Clear402 Funded Agent Round Trip](docs/010-oakgate-clear402-funded-agent-round-trip.md) — Two Inference Credits funded one Mistral answer. The sponsor redeemed the remaining credit in the original OakGate wallet.

[009 · The Clear402 Architectural Boundary](docs/009-funded-agent-harness-integration-and-autonomous-task-execution.md) — Applications own tasks and tools. Clear402 provides paid inference and payment recovery through a framework-independent API and optional Python SDK.

[008 · Walletless Bitcoin Payments for AI Agents](docs/008-walletless-bitcoin-payments-for-ai-agents.md) — A single 77-sat Cashu token paid for three Gemma 3 answers and three sats in fees, leaving 11 sats unspent.

[007 · Clear402 Agent SDK and Agent Harness Integration](docs/007-clear402-agent-sdk-and-agent-harness-integration.md) — An [experimental Python client](sdk/README.md) for checking prices, paying for answers and recovering change within a fixed budget.

[006 · Walletless Funded Agents](docs/006-walletless-funded-agents.md) — A live agent bought two answers with two Inference Credits and refreshed its change directly at Clear Brazil.

[005 · Payment with Change for Funded Agents](docs/005-payment-with-change.md) — An opt-in way to spend one credit from a ten-credit token and recover nine.

[004 · Funded Agents and Pay-Per-Use Services](docs/004-funded-agents.md) — A proposed pilot in which agents buy individual services and providers redeem credits through a treasury.

[Milestone 003 · Decoupling identity, payment and compute provisioning](docs/003-identity-payment-and-compute.md)

[Milestone 002 · HTTP 402 in practice](docs/002-http-402-in-practice.md) · [Milestone 001 · Three ways to pay](docs/001-three-ways-to-pay.md) · [Visitor guide](website/payments.md)

## Docker deployment

[Documentation](https://trbouma.github.io/clear402/) · [Deployment guide](website/deployment.md) · [Beelink and VPN](website/beelink.md) · [Mainstay family](website/family.md)

Docker Compose uses [deploy/routes.yaml](deploy/routes.yaml) for Compute Credits, Clear Credits, ImagineIF Credits and Satellite Shares
from https://clear.safebox.dev at 1 CMU per question with gemma3:1b.
Supply a dedicated initialized Acorn receiver, its home relay and a reachable
Ollama endpoint. Follow the deployment guide before starting the container.
The local chat and health check use http://127.0.0.1:3341/ and /health.
Keep the receipts volume and the same wallet across restarts.

Build the documentation with `poetry install --with docs`
and `poetry run mkdocs build --strict`. GitHub Actions publishes the docs on main and
checks the application image separately.

## Pay from an OpenAI client

Discover configured offers with `GET /v1/models`. Send one non-streaming
text request to `POST /v1/chat/completions` with a single-use, exact-price
Cashu token in the SDK’s API-key field or the `X-Cashu` header. An unpaid
request returns HTTP 402. Use a trusted Clear402 base URL and a fresh token
for each new question. [See the Python example and retry rules](website/api.md#pay-for-chat-completions-with-clear-credits).

### Optional coding conversations

Set `CLEAR402_CODING_SOURCE=inference-mistral` to pilot coding turns on
that named OpenRouter offer, or leave it empty to keep the pilot off.
Choose a tool-capable model and review the cost of larger inputs at your
existing rate. Check for `coding` on the offer in `GET /v1/models`.
The [coding API](website/api-reference/chat-completions.md#coding-conversations)
accepts system instructions, function definitions and tool results.
Only the client can approve and execute a tool. Each new turn buys one
completion at the offer price.

`CLEAR402_CODING_MAX_TOKENS` defaults to 4,096 and accepts 1–8,192.
The lower of the client request and this limit applies to coding.
Ordinary chat on the same model keeps `CLEAR402_OPENROUTER_MAX_TOKENS`.
The coding limit is advertised as `coding.max_tokens`. Increasing it
can increase upstream costs without changing the credit price.

Coding allows 180 seconds for inference. Keep proxy and client deadlines
longer to allow time for settlement. The hosted [coding timeout policy](website/api-reference/chat-completions.md#when-a-coding-response-fails)
uses a 240-second proxy read timeout for marked Mistral coding POSTs
and a 270-second client deadline. Keep automatic proxy retries off and
pass upstream error headers through. Ordinary chat and funding retain
their existing timeouts.

### Optional payment with change

Exact payment remains the default. On a gateway offering the named
`inference-mistral` route, `CLEAR402_CHANGE_LIMITS=inference-mistral=1000`
allows an agent to request change on payments of up to 1,000 Inference Credits.
Merge the [SmartThing example](deploy/smartthing.env) into any existing
route limits. Finish pending purchases before changing the limit because
it changes the quote for every service that uses this offer.

The gateway waits for a confirmed zero-fee split. Keep the receipt database,
its adjacent `.splits` journal and the receiving wallet key together in your
recovery plan. [Configuration, SDK example and retries](website/api.md#payment-with-change).

On change-enabled API routes, [combine up to nine matching Cashu tokens](website/api-reference/chat-completions.md#multiple-tokens-one-change-token)
in one comma-separated `X-Cashu` header. One purchase returns one change
token. The combined amount must fit the existing tender and fee limits.

### Cashu sats with change

A named API offer can accept a sat-denominated `cashuB` token directly.
For a 21-sat answer and a 1-sat mint fee, a 100-sat token returns 78 sats.
The [Python SDK](sdk/README.md#pay-in-cashu-sats) checks the fee cap and
keeps the change for the next request. Leave `CLEAR402_CASHU_SATS` empty
to keep this off. Browser Lightning checkout works independently.

## Prepay a chat

Choose **Prepay requests** before asking a question to buy 2–20 requests
for the selected route. Five requests at the pilot price cost five Clear
credits or 105 sats. You can refill or pay one at a time when you run out.
**Closing the tab loses access to the balance.** Reload and New Chat keep it.
See [how prepayment works](website/payments.md#prepay-several-questions).

## Pay from OakGate

Enable [OakGate QR checkout](website/deployment.md#oakgate-qr-checkout) with
`CLEAR402_QR=1` and rebuild the gateway. The default is off. Ask a question,
choose **Pay with OakGate · Show QR**, then scan and approve once in OakGate
Wallet. Keep the chat tab open. The receiving Acorn confirms the exact Clear
payment before Clear402 runs the question. The QR contains a payment request
and no question text. Existing HTTP 402 clients and pasted tokens keep their
original payment and retry flow.

## Pay with Lightning

Set `CLEAR402_LIGHTNING=1` to offer Lightning alongside Clear payments.
The default is 21 sats per request. Choose **Pay with Lightning** and scan the invoice with a Lightning
wallet. Clear402 uses [the Safebox mint](https://mint.safebox.dev) and
starts the question once the receiver confirms the credit. See the
[deployment instructions](website/deployment.md#lightning-checkout).

## Public admin page

Open `/admin` from the chat for a read-only view of configured models, prices
and wallet collections. The page groups confirmed Acorn receipts and current
balances by exact mint, CMU and keyset. It counts each receipt once, including
payments made before this page was added. Collection history covers the
receipts retained in the wallet and the net price of completed splits retained in the gateway database. Reload to refresh after 30 seconds.
The page shows the last successful snapshot or dashes on a wallet error.
Restrict this path at the proxy if these totals should be private.

## Refresh an existing Docker deployment

Run `./refresh-app.sh` in the deployment checkout. It pulls fast-forward
updates, rebuilds only Clear402 and waits for Docker health. Allow a brief
interruption. See [deployment](website/deployment.md#refresh-the-gateway)
for prerequisites and the timeout option.

## Run locally

Use Python 3.12, Poetry 1.8.2, Git, and an initialized disposable Acorn wallet. Use a single
process and a wallet dedicated to this service. Keep its home relay available.

```sh
poetry env use python3.12
poetry install
poetry run ruff check .
poetry run python -m pytest -q
```

Commit `poetry.lock` alongside `pyproject.toml`. Local installs, CI and the Docker
builder use the locked versions. Safebox-Acorn tracks its `main` branch.
Run `poetry update safebox-acorn` to refresh Acorn or `poetry update` to
refresh all dependencies. Poetry records the resolved Git commit in
`poetry.lock`. Review the changes and rerun the tests before deploying. The host running `./refresh-app.sh`
only needs Docker and Git.

## Choose a model and payment

Select **Model** first. **Pay with** lists its accepted credits and, when
enabled, Lightning. Selecting sats creates no invoice until checkout.
Changing the model or credit starts a fresh chat. A switch between a
credit and Lightning on that route keeps the conversation and pass.

## Configure a rate sheet

For QR funding, read `max_quote_amount` from the selected credit in
`/info`, falling back to `max_amount`. Only Clear Brazil Inference Credits
support 100,000 per request. Other credits and combined claims retain
the 1,000-credit limit. [Funding API](website/api-reference/funding.md)

Start discovery with `GET /info`. Its versioned `services` directory points to
the enabled model catalogues, packaged services, funding and payment operations.
The **Services** link on the home page opens a read-only guide at `/services`.
Existing clients can continue reading `routes`, `funding` and `funding_credits`.

The **Rates** link opens a read-only price comparison at `/rates`.
Choose any price to open chat with that model and payment selected.
Opening a price does not create an invoice.

For a model-by-model pricing file, copy [rates.example.yaml](rates.example.yaml)
to `rates.yaml` and set `CLEAR402_ROUTES=./rates.yaml` in the server environment.
The example offers Mistral Small 3.2 24B exclusively for one Clear Brazil
credit per request from a second mint. Its `lightning_sats: null` setting
disables sat payments for this model. Each hosted provider needs its own API key.
[BTC billing through Numes](website/deployment.md#numes-btc-billing) lets
operators offer Mistral Small 24B and Llama 3.1 8B for one Clear Brazil
Inference Credit per call. Only the gateway needs the BTC inference key.

The optional [Numes route](website/deployment.md#optional-numes-route)
offers DeepSeek V4.1 Flash for one Clear Brazil credit per request. The default Docker route list is unchanged.
See [rate sheet setup](website/routes.md#configure-a-rate-sheet) for pricing,
shared credits and safe changes. Existing route lists still work.

## Configure routes

Copy `routes.example.yaml` to `routes.yaml` in the working directory of the
server and client. Replace the examples with trusted mint identities and
installed Ollama models, [OpenRouter](website/deployment.md#optional-openrouter-routes) or [Numes](website/deployment.md#optional-numes-route). A single route looks like this.

```yaml
routes:
  - mint: https://mint.example.com
    unit: cmu-0011223344556677
    keyset: "01abababababababababababababababababababababababababababababababab"
    model: "gemma3:1b"
    price: 3
```

- Copy the canonical unit and full keyset ID from the same active zero-fee
  entry at the trusted mint's `/v1/keysets`. Quote IDs to preserve leading zeros.
  Use HTTPS or loopback HTTP and omit the trailing slash.
- Add one entry per model and mint/CMU pair. Keep existing entries unchanged.
  Give additional models for the same credit a unique `route_id`. See the
  [shared credit example](website/routes.md#one-credit-several-models).
  Use `lightning_sats` for a custom per-model price. The first is the default for the chat,
  the API and the command-line client. The five fields shown are required. The optional `provider` defaults to `ollama`. The chat
  publishes these settings, so keep credentials out of this file.
- Price is a positive integer in that CMU per request. One `cashuB` or `cashub1` token can
  contain several proofs from the configured keyset, such as 2 + 1 for a
  price of 3. Ordinary payments must match exactly. Only explicitly enabled
  Chat Completions offers can return change. Choose prices the mint can issue within the 8192-character token limit.
- Restart after editing. Set `CLEAR402_ROUTES` to select another file.
  A missing explicitly selected file or invalid configuration stops startup.
  The YAML file replaces all environment routes. Without either file setting
  or local file, the legacy CLEAR402_MINT, CLEAR402_UNIT, CLEAR402_KEYSET,
  CLEAR402_MODEL and CLEAR402_EXTRA_ROUTES settings still work with a default
  price of one. Local `routes.yaml` is ignored by Git.

## Start the service

On the server only, set CLEAR402_RELAY to the wallet's home relay URL and
inject CLEAR402_NSEC privately from the receiving wallet. Never use a
treasurer or mint service key. CLEAR402_DB defaults to receipts.sqlite3 in
the working directory. Keep this database with the wallet across restarts.

```sh
poetry run clear402
```

In a second terminal with the public settings set, run the client.

```sh
curl -i http://127.0.0.1:3341/api/free
curl -i http://127.0.0.1:3341/api/paid
poetry run clear402-client
```

The client checks the pilot challenge before prompting for a disposable
exact-price `cashuB` or `cashub1` token exported from a separate payer wallet. Retain the token
and retry ID privately until the result is known. The client does not update
the payer's wallet. No automatic spending or change is supported.

## Bech32m sharing

OakGate’s `cashub1` and standard `cashuB` spellings carry the same funds.
Clear402 restores the original spelling before checking proofs or binding
a retry. Supported change and funding responses default to `cashuB`.
Request `X-Clear-Token-Format: bech32m` for messages or a compatible
wallet. See [token formats](website/api-reference/overview.md#token-formats).

## Contract and limitations

The paid GET returns 402 with an X-Cashu creqA request. Retry with X-Cashu
containing the token and an Idempotency-Key of 16–128 letters, digits, dashes
or underscores. This extra header and exact payment constraint are pilot
extensions to [NUT-24](https://github.com/cashubtc/nuts/blob/main/24.md).
The client only recognizes this server's encoded challenge.

The server checks mint, unit, full keyset and price before staging a receipt.
Acorn swaps the proofs and credits its Clear balance. Successful retries with
the same token and key return the stored result. SQLite holds hashes, Acorn
receipt IDs and results. Acorn manages bearer material separately.

- 400 indicates a malformed request or policy mismatch.
- 409 indicates a conflicting operation, token or receipt.
- 503 indicates uncertain acceptance or wallet failure. Retry only with the
  same token and key. Reconcile unresolved receipts in Acorn before paying
  again. A failed response does not establish that the transfer failed.

The GET demo returns fixed content. It does not implement exactly-once execution
of downstream services, automatic reconciliation, or a general reverse proxy.
Keep it local with disposable value. Tests use Acorn's token decoder and
simulate wallet acceptance. A live mint and relay exercise is still required.


## Chat demo

Run `poetry run python demo.py` from this checkout on macOS
with the sibling Clear checkout installed in `../clear/.venv` and nak on PATH. The launcher opens a loopback chat with five
disposable payments, a temporary Clear mint, Acorn wallets and an
in-memory relay. Keep the tab open. Reloading loses unused demo notes.
Stop with Ctrl+C. Restart the launcher for fresh demo value.

The regular clear402 server also serves the chat at / with manual token
entry. Only the disposable launcher provides a one-time demo wallet handoff.
POST /api/chat takes a JSON message of up to 500 characters. Each new
message receives a 402 challenge. Confirm the displayed price to send that question to the configured model provider. The request hash binds the text, route, policy and retry
ID. Retry uncertain payments in the same tab.

## Conversational memory

With either model provider the chat remembers up to four recent question-and-answer
pairs in this tab, with a combined limit of 6,000 characters. Each follow-up
still costs one request. Switch payment methods within the same route to
continue a conversation. **New Chat** clears the tab’s conversation and
spending display. Changing routes starts fresh.

The browser uses session storage so recent exchanges survive a reload.
It sends the context with a token payment or when creating a QR order.
The gateway includes it in the existing encrypted pending QR payload for
recovery. Saved answers and payment records follow the existing retention
rules. Clearing the tab does not delete those records.

Set `CLEAR402_HISTORY_TURNS` from 0 to 8 before startup. The default is 4
and 0 disables memory. Preview and paid-stub modes use scripted replies.
See the [optional API field](website/api.md#conversation-history).

## Model routing

Start Ollama on 127.0.0.1:11434 and check the configured models are installed
before paying. The regular service runs on 3341. Choose a route in the chat
to start a new conversation. GET /api/terms lists public routes and the
selected price and challenge. Use the same `?unit=cmu-...` on /, /api/terms,
/api/paid and /api/chat. Include the URL-encoded `mint` query parameter when
a unit appears at several mints. Ambiguous selections fail before payment.
Clients cannot specify a model in the request. Clear402 checks every proof with the configured mint before inference.
By default a matching Acorn receipt releases the answer. With `CLEAR402_EARLY_REPLY=1`, chat returns the answer while payment is pending. Model replies are stored locally and may
contain information from the prompt.

The disposable demo generates its own temporary routes.yaml with one local
mint. It defaults to gemma3:1b and 1 CMU. Override with CLEAR402_MODEL and
CLEAR402_DEMO_PRICE. For a live check with two paid messages, retries and a
replay attempt, run the following with a free demo port.

```sh
CLEAR402_DEMO_PRICE=3 poetry run python demo.py --check
```

In the default mode Clear402 checks the mint's spent list again after generation, then asks
Acorn to accept the token. An unspent result neither authenticates a proof
nor reserves it. Invalid or concurrently spent proofs can consume inference
time. With early replies they can also receive the answer without payment. See [settlement settings](website/deployment.md#early-chat-replies). Keep rate limits on public deployments. A model failure returns 502
before settlement. The gateway saves pending answers privately so a retry
can finish a wallet operation without repeating generation. Keep the same
token, message, route and retry ID. See [recovery](website/api.md).

## Accepted Mint Notes and display names

Each route explicitly allows one mint URL, CMU unit and full keyset ID for
one model. At startup Clear402 reads /v1/keysets once from each configured
mint. It displays the friendly name only for a unique matching unit and
keyset. A missing or ambiguous label falls back to the unit. Restart to
refresh names. Names never authorize payments or select a model.

The disposable launcher publishes Clear Inference Credits. Set
CLEAR402_DEMO_PORT to run a second demo alongside the default on 3342.

### Market Research Wizard pilot

To offer a one-credit market report, add the optional OpenRouter
`perplexity/sonar-pro` row from `rates.example.yaml` to the active rate sheet
with the Clear Brazil Inference Credit identity. Append
`inference-sonar-pro=100000` to the comma-separated `CLEAR402_CHANGE_LIMITS`
and keep the existing OpenRouter credential, change journal and funding
refresh configuration. The tender limit is separate from the one-credit
price. The operator pays upstream search and generation costs.

The fixed-price completion includes a numbered Sources section from provider
citations or URL annotations. Only complete replies with usable HTTPS sources
proceed to payment. Recovery returns the saved report and change under the
original request key. Source links do not guarantee accuracy. The pilot
is disabled unless configured and requires no change to other model rates.
