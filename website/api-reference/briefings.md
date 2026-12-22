# Briefings

**Opt-in pilot.** One World Brief purchase buys a short geopolitical summary with a reporting cutoff, labelled impact and source names. When enabled, open **Briefings** from the Clear402 home page or visit `/briefings`. No chat session is required.

## Check availability for free

Discover the model with `GET /v1/models?operation=briefings` and check the route with `GET /api/terms?route=world-brief`. Only a fresh edition offer authorizes checkout. Replace the example host with your enabled gateway.

```sh
curl -i 'https://gateway.example/v1/briefings?route=world-brief' \
  -H 'Content-Type: application/json' -d '{}'
```

A **402** response includes an `X-Cashu` challenge. Check the JSON fields `price`, `mint`, `unit`, `keyset`, `model`, `edition_id`, `reports`, `cutoff` and `expires`. Times are UTC. A **503** with `no_reports` means there is no usable reporting. No payment is requested. Callers cannot supply URLs, a prompt or a model.

## Buy the reviewed edition

Keep the offer, tender and a private random 64-character lowercase hex retry key until settlement is confirmed. Replace the placeholders below. Never share a real token or retry key.

```http
POST /v1/briefings?route=world-brief HTTP/1.1
Content-Type: application/json
X-Cashu: cashuB<exact-token>
Idempotency-Key: <private-random-key>

{"edition_id":"<edition_id from the 402 response>"}
```

For a larger token, add `X-Clear402-Change` with the value of **this offer’s** `change.quote`. Stay within `change.max_tender`. Omit the header for exact payment. No Lightning, sat or prepaid chat balance is accepted here.

A **200** includes `settlement: "settled"`, the model, edition ID, cutoff, period, and one to three items. Each item has a region, development, analysis and source IDs. Match those IDs to `sources` for publisher names and publication times. Article URLs and headlines stay off the display. Render each item as `region · development` followed by `Impact: analysis`. Each line fits 64 characters. The three text fields total at most 60 words across all items. The model identifier and payment metadata are separate from display text. When paying with change, verify the asset, amount charged and remaining value before saving `payment.change_token`. The browser keeps tokens in memory only. Save the change before leaving.

A new token purchase with an expired edition returns **410**. A gateway **502** for invalid model output comes before token settlement. If delivery is uncertain, **retry the identical request with the same token and key**. A recorded purchase can be recovered after expiry. Never treat a connection failure, payment conflict or pending settlement as an invitation to pay again.

## OakGate QR

Choose **Pay with OakGate** to create an exact payment request. Scan the QR code and confirm the amount and asset in OakGate. Keep the tab open. The page keeps a private checkout key in tab storage so it can resume after a reload.

**QR pays before generation.** Clear402 saves the reviewed reports with the encrypted order. A confirmed payment starts generation. If delivery needs review, retain the displayed reference and contact the operator. There is no automatic refund. Only retry generation when the page explicitly offers it.

## Operator setup

Choose an existing named Clear route for `openrouter://mistralai/mistral-small-3.2-24b-instruct` and configure the normal receiving wallet and OpenRouter key. Replace the sample feed with permitted RSS 2.0 sources before enabling.

```dotenv
CLEAR402_BRIEFING_SOURCE=inference-mistral
CLEAR402_BRIEFING_FEEDS=https://news.example/world.rss
CLEAR402_BRIEFING_PRICE=1
CLEAR402_QR=1
```

Leave the source blank to disable the pilot. A blank price inherits the source rate. The source determines the mint, unit and keyset. Its existing change limit applies when higher than the briefing price. QR uses the existing gateway-wide switch. Reserve the route name `world-brief`. Drain active checkouts before changing configuration.

Use one to six comma-separated direct HTTPS feed URLs. Each has an eight-second timeout and a 512 KiB limit. Redirects, compressed responses, missing or undated articles, future dates and reports older than the 24-hour window are excluded. One qualifying report suffices even if other feeds fail. Feed checks are shared for 30 seconds. Offers live in one gateway process for five minutes. After a restart, review again before starting a new purchase.

Clear402 selects up to twelve reports, deduplicating by headline or link. It sends short excerpts and source metadata to Mistral Small through OpenRouter. The gateway verifies the response format, length and citation IDs. It cannot establish whether a report is true or every inference follows from it. Check feed permissions, sample coverage and summary quality before offering paid access.
