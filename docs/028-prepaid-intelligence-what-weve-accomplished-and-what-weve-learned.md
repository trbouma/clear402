# 028 — Prepaid Intelligence: What We’ve Accomplished and What We’ve Learned

[Visitor overview](../website/milestone-028.md) · [Credit Keys](025-credit-keys-and-prepaid-intelligence.md) · [Provider guide](014-provider-integration.md)

We began with a buyer’s question. Could a device or an agent buy an answer
with the funds it held, keep the change and use it again? By milestone 027
we had also taken the seller’s side. We ran the model on our own GPU, chose
a price, advertised an offer and accepted payment from an existing coding
assistant adapted to use Clear402.

The countdown timer made three independent decisions visible. The provider
decided what an answer cost. The model proposed writing a file. The user
decided whether Goose could write it. A working system needed all three.

## How the pieces fit together

| Component | Responsibility in the experiments |
| --- | --- |
| Clear and the issuing treasury | The treasury authorizes credits. The mint issues notes, checks proofs and prevents reuse of spent notes. |
| OakGate | The user holds credits, issues a bearer token or pays a funding request, and can accept unspent change. |
| SmartThing, Taskwell and Goose | Each client manages its allowance and decides what to ask for and how to use the answer. |
| Clear402 on Beelink | Publishes offers, quotes requests, checks payment, measures usage for metered calls and returns the answer and any change. |
| OpenRouter and Numes | Routed requests to upstream providers in the brokered experiments. The operator kept the upstream credentials. |
| Boumster and Ollama | Supplied the hardware and inference engine for the self-hosted experiment. Clear402 reached Ollama over a private connection. |
| Qwen3 8B | Generated the structured file-write request and the confirmation for the timer. |

The [funding gateway](016-clear402-funding-gateway.md) lets a client obtain
credits before it needs an answer. At purchase time, the client can present
a **Credit Key**, a Cashu bearer token representing accepted value. Once
settled, the original proofs are spent. The client saves a replacement key
for any change. The *tokens* on the model’s usage report are pieces of
input and output measured for pricing. They cannot be spent.

## What a model can do depends on how it is served

A model name alone was a poor guide to whether a particular offer would
work in a harness. We had to test the model, inference engine, API adapter
and client together.

| Capability | What to verify before relying on it |
| --- | --- |
| Chat and conversation | Can the endpoint answer a prompt and use earlier messages supplied on the next turn? |
| System instructions | Does the endpoint accept the role and preserve the instructions through follow-ups? |
| Structured output | Can the application validate a result with the required fields, as in a [decision](011-pay-per-decision-inference-services.md)? |
| Tool calling | Does the response carry a named call, arguments and an ID? Can the model use a result returned with that ID? |
| Reasoning and output | Does reasoning consume the available generation budget? Can the configured model finish a useful answer within it? |
| Context window | Can instructions, tool definitions, prior turns, tool results and a new reply fit together? |
| Usage and caching | Which counts does the provider report? Are cached tokens included in the input total? |

Vision and streaming are separate capabilities to check when an application
needs them. Our coding pilot used non-streaming responses. A successful
coding test establishes neither vision support nor streaming support.

On Boumster, Qwen2.5 Coder 3B and 7B generated code in chat but returned
tool requests as text in our tests. We kept those offers chat-only.
Qwen3 8B with thinking disabled returned structured calls and used the
results. That qualified the **specific offer** for Goose. It also explains
why a model useful in Taskwell’s Local Wizard could be absent from Goose’s
[compatible coding catalogue](026-automatic-model-and-rate-discovery.md).

## Three ways to spend an allowance

| Consumer | What the user asked for | What we observed |
| --- | --- | --- |
| [SmartThing](https://smartthing.safebox.dev/milestone-004/) | Show a fresh world briefing on the CrowPanel | A funded device bought a packaged service for one credit and resumed its rotation. |
| [Taskwell](https://trbouma.github.io/taskwell/milestone-005/) | Build a Bitcoin Savings Calculator | The hosted harness returned an application. At the rates used then, 67 input and 2,570 output tokens cost 2,637 credits. |
| [Goose](027-self-hosted-prepaid-intelligence.md) | Create a countdown timer on the Mac | The Clear402-enabled fork executed a local tool and bought a follow-up. Two responses cost 184 credits. |

These are historical offers with different rates and workloads. Comparing
their totals alone would tell us little about model quality or efficiency.
The common feature was that the buyer could fund the work without handing
the client an upstream provider API Key.

## What the countdown timer taught us

The first answer contained the HTML and a structured request to write
`timer.html`. Goose obtained approval, wrote the file locally and sent
the tool result back. The model then confirmed completion. Clear402
settled the two responses separately.

| Turn | Opening credits | Input tokens | Output tokens | Charge | Change |
| --- | ---: | ---: | ---: | ---: | ---: |
| Propose the write | 563 | 1,197 | 305 | 153 | 410 |
| Confirm the result | 410 | 1,711 | 61 | 31 | 379 |

On the second turn, three limits applied at once.

- **Funds.** The 410 credits could buy 820 output tokens at the advertised rate.
- **Per-call policy.** The client and offer allowed at most 1,024 credits and 2,048 output tokens for an answer.
- **Context.** The gateway’s conservative input bound was 7,583 in an 8,192-token window. That left room for 609 output tokens.

Goose reduced its request to 609 before asking for a quote. The provider
reported 61 output tokens and charged 31 credits. The input bound used
serialized request bytes plus an overhead allowance. It served a different
purpose from the 1,711 input tokens the model actually processed.

The preceding digital clock test had failed at this point. Its write
succeeded, then the follow-up quote was rejected before payment. The
[Goose adjustment](https://github.com/trbouma/goose/commit/7f64612610907e219d6e1d7daa96240037e40a8b)
preserved the conversation and reduced only the requested answer length.
When no room remains, the user still needs a shorter history or a fresh session.

## What a provider can price

A fixed price suits a bounded service such as a single briefing. An open-ended
coding task can require a series of calls of very different sizes. Each
turn may send the same files, instructions and earlier results again.
A provider can set separate rates per million tokens for new input,
cached input and output, all in one accepted credit unit.

For an uncapped metered charge with cached input included in total input,
the calculation is

```text
uncached = total_input - cached_input
weighted = uncached × input_rate + cached_input × cached_rate + output × output_rate
credits  = ceil(weighted / 1,000,000)
```

The timer’s rates were zero for both kinds of input and 500,000 for
output. Rounding each call separately gives 153 + 31 = **184 credits**.
Pooling the 366 output tokens and rounding once would give 183. The
settlement unit matters.

[Our OpenRouter study](024-the-economics-of-prepaid-intelligence.md)
matched 52 Qwen calls to 387,450 credits and US$0.0860436 in model fees.
About 89% of input was cached. Even with the discount, reading cost more
than writing in that sample. Free input for a buyer can still cost the
provider money. In pass-through mode the provider can also absorb usage
above the buyer’s ceiling. The timer used standard mode.

Those measurements establish neither a credit exchange rate nor a profit
margin. A self-hosted operator also needs the cost of hardware, power,
idle capacity and operations, along with the value realized on redemption.

## What belongs in the harness

The ordinary path should be simple. Discover a compatible offer, obtain a
quote, pay, verify the receipt and save the change. The payment integration
must preserve the request and reserved funds across interruptions. When
settlement is uncertain, recover the saved purchase or obtain verified
cancellation before reusing funds. A retry of the work could otherwise
become a second purchase.

The harness controls local permissions, task progress and the quality of
the result. It may also summarize history or avoid repeated inspections.
[Goose exhausted a second allowance](023-the-complete-lifecycle-of-a-funded-agent.md)
after replenishment because the long conversation continued. Adding funds
did nothing to shorten the next prompt. A bearer key also needs protection
against copying. A finite balance bounds the funds at risk, while access
to files and shell commands requires separate controls.

## What remains open

We demonstrated prepaid access through brokers and directly hosted inference,
automatic offer discovery, metering, change, recovery, depletion and replenishment.
The timer also kept counting below zero. A receipt establishes what the model
delivered and charged. It cannot certify the resulting application.

The next tests should measure concurrent demand on a shared GPU, compare
the cost of completed tasks including failed calls and revisions, and
repeat discovery and settlement with an independent provider. Giving
[subagents separate allowances](022-funded-subagents-and-the-distribution-of-purchasing-power.md)
remains a design to validate, including how each one returns unused funds.
