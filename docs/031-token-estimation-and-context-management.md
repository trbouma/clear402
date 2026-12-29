# 031 — Token Estimation and Context Management

**Status** — The Qwen3 8B session estimator is implemented and tested. Configurable estimation across providers is a design proposal.

[Visitor overview](../website/milestone-031.md) · [Session trials](029-ecash-backed-ephemeral-api-sessions.md) · [Metered settlement](019-metered-inference-and-usage-based-settlement.md)

## Decision

Let the operator choose a token estimator for each model deployment. The provider knows which tokenizer, chat template and context window it serves. Clear402 needs a defensible input bound to limit generation before spending. A client such as Goose should be able to send its usual conversation without installing a tokenizer for every provider.

Keep three decisions separate. The estimator predicts the input size. The gateway determines how much output fits the context and spending limits. Settlement uses validated provider usage and the rates agreed for that purchase.

## Evidence from the Retro Digital Clock

On 29 December 2026, unmodified Goose Desktop used Qwen3 8B on Boumster to build a clock. The second of four calls included 17 tool definitions. Treating each byte of the serialized request as a token put the prompt alone over the context limit. The local estimator allowed Clear402 to accept the turn.

| Stage | Quantity | Meaning |
| --- | ---: | --- |
| Serialized request | 18,183 bytes | The conservative byte estimate would reject it |
| Locally rendered prompt | 4,029 tokens | Qwen3 tokenizer estimate |
| Safety margin | 256 tokens | Allowance for formatting differences |
| Input bound | 4,285 tokens | Estimate plus margin |
| Remaining context | 3,907 tokens | 8,192 − 4,285 |
| Output ceiling during the trial | 2,048 tokens | The offer limited generation further |
| Ollama usage | 3,365 input, 110 output | Actual counts reported for this call |
| Settlement | 55 Inference Credits | Free input and 500,000 credits per million output tokens |

The **55-credit charge** covered the tool call. The entire clock cost **721 credits**. The later 4,096-token offer would still leave at most 3,907 output tokens for the same estimated input, assuming a sufficient balance and client request. The 256-token margin is a deployment choice. One successful observation does not establish a universal margin.

## Current implementation

- [Session inference](../clear402/session_inference.py) calls the local estimator for Boumster’s Qwen3 8B coding route. It runs the count off the event loop and outside the payment transaction. The client cannot supply a trusted count.
- [Prompt rendering](../clear402/qwen3.py) approximates Ollama’s non-thinking template, including system instructions, tool schemas, calls and results. The [bundled tokenizer](../clear402/qwen3_data/README.md) matches the deployed vocabulary and merges. Rendering is for sizing only. Clear402 forwards the structured conversation.
- If tokenization fails, the session adapter falls back to the canonical request’s UTF-8 byte length plus overhead. It can lower the output allowance. If no space remains, it returns `context_length_exceeded` before reservation. It never silently drops history or tool results.
- [Metering](../clear402/metered.py) keeps native coding quotes reproducible with their existing byte calculation. The Qwen3 session estimate does not apply to OpenRouter Qwen3 Coder or direct Gemini. Existing pass-through terms retain their separate rules.

## Proposed provider capability

Configure estimation per deployment and operation. Two servers can host the same weights with different templates, thinking modes and context lengths. Each should be able to select a different method.

| Method | Use when | Operational requirement |
| --- | --- | --- |
| Provider count | The serving backend can count the exact request before generation | Use the selected provider’s authorized endpoint, bound latency and avoid triggering generation |
| Local tokenizer | The operator can match the deployed tokenizer and prompt template | Pin the tokenizer and template revision, check integrity and recalibrate after upgrades |
| Conservative estimate | Neither counter is available or the approved fallback is needed | Use a tested byte bound plus overhead. Expect some false rejections |

Illustrative configuration for the current Boumster strategy follows. **These field names are proposed. They are not supported configuration keys.**

```yaml
model: "qwen3:8b"
context_tokens: 8192
output_limit: 4096
estimation:
  method: local_tokenizer
  profile: qwen3_8b_ollama_no_think
  margin_tokens: 256
  fallback: conservative_bytes
```

Publish the effective method, context window and output ceiling alongside model capabilities in `/info` and authenticated `/v1/models`. Keep counter URLs and credentials private. Clients can use these hints to plan work. The gateway remains responsible for enforcing the limits.

## Request and recovery rules

1. Validate the request and select the route. Count the complete representation that the backend will see. Never send a private prompt to a different provider to obtain an estimate.
2. Reject missing, negative, fractional or implausible counts. On a timeout or counter failure, use the configured safe fallback or decline before reserving funds. Keep the counting call outside the wallet lock.
3. Add the margin once. For standard metered sessions, limit output to the smallest of the client request, model ceiling, remaining context and affordable output. Distinguish an exhausted context from insufficient credits. Let the harness decide whether to shorten history or switch models.
4. Bind the effective limits and rate terms to the purchase. Preserve existing quote formats for clients that reproduce them. Never reprice a pending purchase or regenerate an answer to recover it after a configuration change.
5. Validate returned input, cached input and output against the agreed terms. Cached input is a subset of input. Apply the agreed rates and round the aggregate charge up once per call. Never substitute an estimate for missing or inconsistent usage. Preserve the existing recovery path for an uncertain payment.

## Acceptance tests for a configurable implementation

Start with the [Qwen3 session regressions](../tests/test_qwen3_session.py). Replay representative prompts containing multiple languages, JSON schemas and tool results. Compare estimates with provider usage by model revision. Track underestimates, unnecessary rejections and counting latency without storing prompt text.

Test the last token that fits, one token over, an exhausted balance, timeout, malformed count and a changed template. Verify that rejected requests cause no purchase, accepted requests retain the complete history and completed purchases replay at their original charge. Confirm that native quotes, fixed-price services and routes without a local tokenizer remain compatible.
