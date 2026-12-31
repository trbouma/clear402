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

## World Brief · GDELT edition

Use this edition for a quick look at recently observed headlines. It costs
**one Inference Credit** with the Clear Brazil Inference Credits source.
The regular World Brief continues to use its configured RSS feeds and
Mistral Small. Existing SmartThing firmware checks for that model and
continues to request the regular edition.

Configure World Brief first. Set `CLEAR402_BRIEFING_GDELT=1` and recreate
the service to add **GDELT edition** to the Briefings page. This option
defaults to off. Reserve the route name `world-brief-gdelt`. The edition
inherits the source asset and applicable change limit. The regular
briefing price override does not change the GDELT price. Keep both routes
available until outstanding payment and QR recoveries are complete.

Visit `/briefings/gdelt` or check the public offer without payment.

```sh
curl -i 'https://gateway.example/v1/briefings?route=world-brief-gdelt' \
  -H 'Content-Type: application/json' -d '{}'
```

Use the same purchase steps as above with the **GDELT route**, its edition
ID and its own change quote. The terms endpoint is
`/api/terms?route=world-brief-gdelt`. OakGate QR is available if enabled.
The offer identifies `openrouter://nvidia/nemotron-3.5-super-vl:free`,
`period` of `30m` and `headlines_only` set to true. Free model capacity
can be limited. Input and output prices are capped at zero. There is no
automatic switch to a paid model. A generation failure before token
settlement leaves the token unspent. For an already paid QR order, use
the offered generation retry after a rate limit. Keep the original
checkout reference if the order requires review.

The [GDELT Project](https://www.gdeltproject.org/) supplies the
[Article List feed](https://blog.gdeltproject.org/announcing-the-gdelt-article-list-rss-feed/).
Clear402 checks the feed on demand, sharing checks for 30 seconds. It
selects up to 12 distinct headlines from approved publisher domains,
at most two per publisher. The reader rejects redirects, oversized
responses and headlines outside the 30-minute discovery window. No
qualifying headlines means no offer. The model sees headlines, publisher
domains, observation times and source IDs. Clear402 never follows the
article links. A headline can refer to an older event, and a short
summary can miss context or reflect a disputed claim.

Each cited source uses `observed_at` for discovery time. It does not
establish when a story was written or when an event occurred. Retain
the response's `attribution` link and credit the GDELT Project when
displaying or redistributing GDELT data.

## Daily Mix collections

A CrowPanel can also purchase **64 cards for one credit**. The collection
contains 16 historical facts, 16 words of encouragement, 16 attributed poetry
excerpts and 16 household tips. Clear402 selects and orders them from an
editorial catalogue of 160 entries. Consecutive UTC dates have no cards in
common. Cards can recur on later dates. The service uses no inference call,
RSS request or customer prompt for this product.

Enable World Brief with the Inference Credits route and change support,
then set `CLEAR402_DAILY_MIX=1` and recreate Clear402. This option defaults
to off. It uses the World Brief asset, a separate change quote and a fixed
one-credit price. Changing the World Brief price leaves this price unchanged.
Check the offer before enabling automatic purchases on devices.

```sh
curl -i 'https://gateway.example/v1/collections?route=daily-mix' \
  -H 'Content-Type: application/json' -d '{}'
```

The unpaid **402** includes the challenge, asset, price, UTC `date`,
`edition_id`, `per_category`, version and product identifier
`clear402://daily-mix-v1`. Use the same endpoint with the reviewed
`{"edition_id":"<id>"}`, `X-Cashu`, private `Idempotency-Key` and this
collection's `X-Clear402-Change` quote for an overpayment. Exact payments
omit the change header. Only Clear tokens are supported.

A settled **200** includes `cards` in the four groups above. Each ASCII
string uses `|` between display lines. Poetry adds a third field for the
author and title. A single-line excerpt has an empty second field.
Verify the edition, date, settlement and any change before committing the
new balance. Keep the exact original request and quote for recovery.
`GET /api/terms?route=daily-mix` exposes the current terms without selecting
a new date. Retries of a completed purchase retrieve its original cards and
change after midnight. A new payment for an expired edition is refused.
The device enforces the daily spending limit. A different `Idempotency-Key` and
new funds constitute a separate purchase.
