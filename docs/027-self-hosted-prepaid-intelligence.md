# 027 — Self-Hosted Prepaid Intelligence

**Goose built a countdown timer for 184 Inference Credits using Qwen3 8B running on our own GPU.**

[Visitor overview](../website/milestone-027.md) · [Automatic discovery](026-automatic-model-and-rate-discovery.md) · [Metered settlement](019-metered-inference-and-usage-based-settlement.md) · [Provider setup](../website/deployment.md#boumster-qwen3-8b-coding)

## What we tested

On 28 December 2026 (Toronto time), we asked the Clear402-enabled Goose CLI
to create a five-minute countdown with Start, Pause and Reset controls in
one self-contained file, `timer.html`. We wanted to see whether a provider
running its own model could offer the same prepaid experience Goose had
already used with models served through OpenRouter.

The 761 credits left after [milestone 026](026-automatic-model-and-rate-discovery.md)
funded a separate digital clock request costing 198 credits. That left
**563 Clear Brazil Inference Credits** for the countdown timer.

## Who did what

1. **Goose on the Mac** discovered the coding offer at
   `GET /v1/models?operation=metered-coding`. It requested a quote in
   standard mode and paid with its [Credit Key](025-credit-keys-and-prepaid-intelligence.md).
2. **Clear402 on Beelink** handled the quote, metering and settlement for
   `metered-boumster-qwen3-8b-coding`. It sent the model request over a
   private connection to Boumster. Goose needed no Ollama credentials or
   direct connection to the GPU host.
3. **Ollama on Boumster** ran `qwen3:8b` on the Radeon GPU with thinking
   disabled. The first response contained a structured request to write
   the file. Goose executed the approved write locally.
4. **Goose** used the replacement Credit Key worth 410 credits for the
   follow-up, which included the tool result. Qwen confirmed completion.
   Goose retained the new change key worth 379 credits.

## Reconcile the two settlements

The offer charged 500,000 Inference Credits per million output tokens.
Both cached and uncached input were free. Clear402 rounded each response
up to a whole credit.

| Turn | Opening credits | Input tokens | Output tokens | Charged | Change |
| --- | ---: | ---: | ---: | ---: | ---: |
| Request the file write | 563 | 1,197 | 305 | 153 | 410 |
| Confirm the result | 410 | 1,711 | 61 | 31 | 379 |

The model read 2,908 tokens and generated 366. Each call produced an odd
number of output tokens, so each incurred half a credit of rounding.
The two receipts show **153 + 31 = 184 credits**, one more than rounding
the combined usage once. Goose reported **563 − 184 = 379** available.
Beelink showed no pending answers or unsettled payment jobs at verification.

## Why the second quote succeeded

The earlier clock session exposed a failure after the file write.
Goose could afford a longer answer than the gateway could safely fit
alongside the conversation. The gateway rejected that follow-up before
payment. For the timer, Goose adjusted the answer length before asking
for the quote.

| Quote constraint | File write | Confirmation |
| --- | ---: | ---: |
| Spending ceiling in credits | 563 | 410 |
| Output tokens affordable | 1,126 | 820 |
| Conservative input bound | 6,233 | 7,583 |
| Room left in the 8,192-token window | 1,959 | 609 |
| Quoted output limit | 1,126 | 609 |

The offer allowed up to 2,048 output tokens and 1,024 credits per call.
Goose used the smaller available balance on each turn. For the second
turn, it reduced the output allowance from **820 to 609 tokens** while
preserving the tool history. The input bound counts serialized request
bytes plus 256 for overhead. It is a conservative sizing rule, distinct
from the 1,711 input tokens Ollama reported. The 61 output tokens actually
generated determined the 31-credit charge.

## What this demonstrates

An operator can set a price for inference on its own hardware and use
Clear402 for discovery, payment and change. Neither call required a
third-party inference broker. The Mac still sent conversation data to
Beelink and Boumster. The experiment measured the buyer’s charge and
did not measure electricity, hardware costs or provider margin.

The receipts confirm delivery of two responses. Reviewing the generated
file revealed a separate application bug. Its interval continues past
zero. Testing the code remains the responsibility of the person or agent
using the result.

[Clear402 adapter](https://github.com/trbouma/clear402/commit/98ac4f9dfeeebd9508599e0c30bba04072827f67) · [Goose output adjustment](https://github.com/trbouma/goose/commit/7f64612610907e219d6e1d7daa96240037e40a8b)
