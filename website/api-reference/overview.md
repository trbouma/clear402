---
title: API reference
description: Discover Clear402 models, request an HTTP 402 quote and pay for a chat completion with Clear credits or Cashu sats.
---

# API reference

Clear402 lets an app or agent buy one AI answer at a time. Choose a model, check its price and send a Cashu token with the request. The caller needs no Clear402 account or provider API key.

[Get a free quote](#quickstart){ .md-button .md-button--primary }
[Browse live rates](https://compute.safebox.dev/rates){ .md-button }

## Base URL

```text
https://compute.safebox.dev/v1
```

Use this base URL with an OpenAI client. Native endpoints such as `/api/terms` use the gateway root, `https://compute.safebox.dev`.

!!! info "OpenAI compatibility"
    Clear402 supports model discovery and one non-streaming text completion per request. It accepts a subset of Chat Completions. Streaming, tools, system messages and generation parameters such as `temperature` are unsupported.

## Endpoints

| Method | Path | What it does |
| --- | --- | --- |
| <span class="api-method">GET</span> | [`/v1/models`](models.md) | Lists models, accepted assets and prices. Free. |
| <span class="api-method">GET</span> | [`/api/terms`](models.md#route-terms) | Returns the selected offer, challenge and limits. Free. |
| <span class="api-method api-post">POST</span> | [`/v1/chat/completions`](chat-completions.md) | Quotes a request or returns one paid answer. |
| <span class="api-method">GET</span> | [`/api/settlement`](../api.md#payment-timing) | Checks a private settlement ticket after an early reply. |

For browser chat, Lightning invoices, OakGate QR checkout and prepaid requests, see the [native HTTP API](../api.md).

## Quickstart

This example requests a quote for Mistral using Inference Credits from Clear Brazil. It sends no funds and runs no inference. Check the [live catalog](https://compute.safebox.dev/v1/models) for current model and route IDs.

=== "cURL"

    ```bash
    curl -i 'https://compute.safebox.dev/v1/chat/completions?route=inference-mistral' \
      -H 'Content-Type: application/json' \
      -d '{
        "model": "openrouter://mistralai/mistral-small-3.2-24b-instruct",
        "messages": [{"role": "user", "content": "What is a funded agent?"}]
      }'
    ```

=== "Python"

    ```python
    import httpx

    response = httpx.post(
        "https://compute.safebox.dev/v1/chat/completions",
        params={"route": "inference-mistral"},
        json={
            "model": "openrouter://mistralai/mistral-small-3.2-24b-instruct",
            "messages": [{"role": "user", "content": "What is a funded agent?"}],
        },
        follow_redirects=False,
    )
    if response.status_code == 402:
        print(response.json()["error"]["message"])
        challenge = response.headers["X-Cashu"]
    else:
        response.raise_for_status()
    ```

**HTTP 402 Payment Required** is the expected response. The `X-Cashu` response header carries a `creqA` payment request. The JSON body describes the price.

```json
{
  "error": {
    "message": "1 CMU required",
    "type": "invalid_request_error",
    "param": null,
    "code": "payment_required"
  }
}
```

## Authentication and payment

The token itself carries spendable value. Check the [offer and challenge](models.md#verify-an-offer) before paying. Repeat the same request with **one** of these headers.

=== "OpenAI client"

    ```http
    Authorization: Bearer <cashuB-token>
    ```

=== "Native HTTP"

    ```http
    X-Cashu: <cashuB-token>
    ```

For exact Clear payments, the token must match the quoted price. Larger Clear tokens and all direct Cashu sat payments require the [change headers](chat-completions.md#payment-with-change).

!!! warning "Protect the payment"
    Anyone holding a token can spend it. Keep tokens, change and retry keys out of URLs, logs, browser source and prompts. Use a trusted HTTPS gateway, disable redirects and save the original purchase securely before sending.

## Response format

A paid request returns HTTP 200. Read the answer from `choices[0].message.content`. An example response follows.

```json
{
  "id": "chatcmpl-2c4ad3cb5fb548c0a7b0808988bf7eca",
  "object": "chat.completion",
  "created": 1797897600,
  "model": "openrouter://mistralai/mistral-small-3.2-24b-instruct",
  "choices": [{
    "index": 0,
    "message": {"role": "assistant", "content": "A funded agent spends a budget supplied by its sponsor."},
    "finish_reason": "stop"
  }]
}
```

A response can also contain `payment`, `ticket` or `settlement`. Store these privately before passing the answer to your application. If settlement is pending, [check the ticket](../api.md#payment-timing).

## Errors and retries

| HTTP | Meaning | Client action |
| --- | --- | --- |
| 400 | Invalid request, selector or payment | Read `error.code` and `error.message`. Check the model, offer and body. |
| 402 | Payment required | Verify the price and mint in the challenge before paying. |
| 404 | Model or endpoint unavailable | Refresh the catalog and check the base URL. |
| 409 | Conflict, stale quote or payment already submitted | Reconcile the original purchase before spending again. |
| 413 | Request too large | Reduce the request body or conversation history. |
| 502 | Model or upstream failure | Check whether payment was attempted. Treat an unclear result as uncertain. |
| 503 or timeout | Outcome uncertain | Recover using the identical purchase. Never send a second token to recover the first. |

## Limits and SDKs

One request buys one answer. The last question can contain up to 500 characters. The gateway advertises [history and payment limits](models.md#route-terms) per offer. Network rate limits depend on the deployment.

- **[OpenAI Python client](chat-completions.md#exact-clear-payment)** — pay for one answer with an exact-value Clear token.
- **[Clear402 Python Agent SDK](https://github.com/trbouma/clear402/blob/main/sdk/README.md)** — manage a funded budget, payment checks, encrypted recovery and change.
- **[HTTP API and retries](../api.md)** — integrate native chat, prepaid packs or a wallet-assisted checkout.
