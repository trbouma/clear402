# Decisions

<span class="api-method api-post">POST</span> `/v1/decisions?route=<route-id>`

!!! info "Optional pilot · disabled by default"
    One Clear payment buys one yes/no assessment. Operators can run Gemma 3 locally through Ollama or use DeepSeek V4.1 Flash through Numes.
    Callers can pay without an account at the inference provider. Estimates are uncalibrated.

## Try it in the browser

When the pilot is enabled, open **Decisions** from the chat home page
or visit `/decisions`. The page shows the configured model, mint and price.
Choose **Try an example** or enter your own situation and yes/no question.
**Review payment** checks the offer without spending credits.

Paste a Clear `cashuB` token from OakGate. For a token worth more than the
price, select **Larger token** if offered. Choose **Pay and evaluate**.
The percentage shows the model's confidence in the displayed answer.
For example, a yes score of 0.1 displays as **No · 90%**. Expand **View API
request and response** to see the yes score without payment secrets.

Keep the tab open and retain your original token. If the response is
interrupted, choose **Retry same purchase**. The retry key lives only in
the open page. Reloading or closing it loses that key. Use **Copy change**
and redeem the token in OakGate Scan before leaving or starting over.

## Enable on a test gateway

### Local Gemma

Choose a configured Clear offer whose model is `gemma3:1b` or `gemma3:4b`.
Ensure the model is installed on the gateway's configured Ollama server.
Set `CLEAR402_DECISION_SOURCE` to that offer's route ID, or use `@default`
when the default offer qualifies. The decision route inherits the model,
mint, unit, keyset and per-request price. It reserves the name `decision-gemma`.

For example, if a one-credit Gemma offer already has the ID `gemma-local`,
use the following setting and recreate the gateway.

```dotenv
CLEAR402_DECISION_SOURCE=gemma-local
```

### Mistral Small through OpenRouter

Configure `CLEAR402_OPENROUTER_API_KEY` privately and recreate the gateway
with the following settings for a one-credit Inference Credit source.

```dotenv
CLEAR402_DECISION_SOURCE=inference-mistral
CLEAR402_DECISION_MODEL=openrouter://mistralai/mistral-small-3.2-24b-instruct
```

Select `POST /v1/decisions?route=decision-mistral` with the exact model ID.
OpenRouter and its model provider receive the state and question. Clear402
validates the structured answer before settlement. Discover the current
offer before paying. Saved purchases stay bound to their original route.

### Hosted DeepSeek

To charge one Inference Credit from Clear Brazil, use an existing one-credit
Clear route such as `inference-mistral` and configure `CLEAR402_NUMES_API_KEY` privately.

```dotenv
CLEAR402_DECISION_SOURCE=inference-mistral
CLEAR402_DECISION_MODEL=numes://deepseek/deepseek-v4.1-flash:free
```

Recreate the gateway. Use `POST /v1/decisions?route=decision-deepseek`
and the full model ID above. The source supplies the payment terms. Its
chat model stays unchanged. The `:free` suffix describes the upstream
model. Check the gateway price before submitting a token.

Numes receives the state and question. Keep sensitive data out of both.
Clear402 keeps payment headers and chat history out of the model request.
There is no automatic fallback to a paid model.

The [live OakGate test](../milestone-011.md) used this route with two
Inference Credits from Clear Brazil. Check the [current decision offer](https://compute.safebox.dev/v1/models?operation=decisions)
and [Mistral payment terms](https://compute.safebox.dev/api/terms?route=decision-mistral)
before funding a new request.

### Payment settings

If that source already supports Clear change, the pilot inherits its
tender limit and generates a distinct change quote. For exact-only testing
leave the existing change settings alone. Enabling change for a new source
also enables it for that source's chat offer. Review the
[change requirements](../api.md#payment-with-change) before doing so.

An empty `CLEAR402_DECISION_SOURCE` disables the pilot. Keep the same source and limits while
recovering a purchase. No decision route is added to browser chat, prepaid
requests, Lightning, QR checkout or direct Cashu sat payments.

## Discover and quote

Run these commands against your test gateway. Check for `operation: "decisions"`
in the offer and use the exact advertised model ID. Ordinary model discovery
stays unchanged. The following example assumes the 1B model.

```bash
base=http://127.0.0.1:3341
curl -sS "$base/v1/models?operation=decisions"
curl -sS "$base/api/terms?route=decision-gemma"
curl -i "$base/v1/decisions?route=decision-gemma" \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "gemma3:1b",
    "state": {"report": "All services are offline. Urgent help needed."},
    "questions": {
      "urgent": {"type": "noul", "instructions": "Does this need immediate review?"}
    }
  }'
```

A valid unpaid request returns HTTP 402 with a Cashu challenge. It runs no
inference. Unknown models return 404. Invalid inputs or routes return 400.

| Field | Pilot constraints |
| --- | --- |
| `state` | Nonempty text, object or array. Up to 4,096 UTF-8 bytes in compact JSON, including string quotes. |
| `questions` | One question. Its ID starts with an ASCII letter and contains up to 64 letters, digits, underscores or hyphens. |
| `type` | Only `noul`, a yes/no question. |
| `instructions` | 1–500 characters with some non-whitespace text. |

## Pay and recover

Use HTTPS for real funds. Verify the challenge and [payment identity](models.md#verify-an-offer)
before sending the same request with one exact Clear `cashuB` or `cashub1` token in
`X-Cashu` or the Bearer header. To overpay, use the [change headers](chat-completions.md#payment-with-change)
with the **decision offer's** quote and a saved 64-character lowercase hex
retry key. The pilot always waits for settlement, even on early-reply gateways.

An illustrative exact payment returns HTTP 200.

```json
{
  "model": "gemma3:1b",
  "calibrated": false,
  "answers": {"urgent": {"type": "noul", "noul": 0.9}},
  "usage": {"input_tokens": 94, "output_tokens": 12, "total_tokens": 106},
  "settlement": "settled"
}
```

`answers.urgent.noul` estimates the chance of a yes answer. The adapter asks
the model for a classification and confidence, then uses confidence for yes and
one minus confidence for no. Usage is optional. Change purchases also return
`payment.change_token`. Keep the payment details private.

Invalid model output fails before collection. After a timeout, HTTP 502 or HTTP 503,
resume the identical purchase with the original token, key, state and
question. A changed request with the same payment conflicts. Replaying a
settled purchase returns the original result and any original change.
Reconcile conflicts before spending again.

[What the pilot tested](../milestone-011.md) · [Python SDK example](https://github.com/trbouma/clear402/blob/main/sdk/README.md#buy-a-decision)


### Paying with multiple Clear tokens

When the decision offer advertises `change.max_tokens`, use the
[ordered X-Cashu list](chat-completions.md#multiple-tokens-one-change-token)
with the decision route's own quote. The result includes one change token.
