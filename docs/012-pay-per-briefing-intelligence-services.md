# 012 — Pay-Per-Briefing Intelligence Services

**Opt-in gateway pilot · 22 December 2026 · CrowPanel hardware verification pending**

[Visitor overview](../website/milestone-012.md) · [009 — Architectural boundary](009-funded-agent-harness-integration-and-autonomous-task-execution.md) · [011 — Pay-per-decision](011-pay-per-decision-inference-services.md) · [SmartThing 001 — Funded Things](https://smartthing.safebox.dev/milestone-001/)

## One more service on the rate sheet

**A briefing is a value-added, pay-per-use inference service.** With
direct inference, the buyer supplies the question and any background
material. With a briefing, the provider also finds current reporting,
selects the relevant items and prepares the prompt. The buyer pays one
quoted price for a dated summary with sources.

| Offering | Buyer supplies | Provider delivers |
| --- | --- | --- |
| Direct inference | A prompt and optional context | A model response |
| Decision | A situation and a question to assess | A structured assessment |
| World Brief | A selection from the rate sheet, such as World Brief | A fresh summary with a reporting cutoff, sources and labelled analysis |

The same model could serve all three. Give the briefing its own entry
on the [rate sheet](../website/routes.md#configure-a-rate-sheet) so the
provider can charge for sourcing and preparation. The buyer sees one
price before authorizing payment. The [live pilot](https://compute.safebox.dev/briefings) accepts one Clear Brazil Inference Credit. [013](013-intelligence-credits-and-pay-per-use-intelligence-services.md) proposes a separate Intelligence Credit program.

## Gateway pilot

The [API and configuration guide](../website/api-reference/briefings.md) covers the dedicated `/briefings` page and programmatic checkout. The pilot uses Mistral Small 3.2 through OpenRouter. Exact Clear payments and payments with change settle after output validation. **OakGate QR prepays** using the existing checkout. The encrypted order pins its source snapshot. Invalid output after QR payment requires review, with no automatic refund.

Local tests use synthetic feeds, payments and model responses. The pilot remains disabled by default.

## Source preparation

Start with one opt-in Clear402 route, one language and a short list of
approved RSS feeds. One Python module inside Clear402 can prepare the
model input and check the output. The pilot needs no separate publisher
service, crawler, vector database, embeddings or background scheduler.

1. **Collect.** At request time, fetch the configured feeds with time
   and size limits. Use only permitted material. Retain the source name,
   headline, link, publication time and a short excerpt. Accept no
   caller-supplied feed URLs.
2. **Select.** Filter to the preceding 24 hours using publication times,
   deduplicate by headline and URL, then ask the model to group related reports into up to three developments. Reworded wire copies can still slip through. Check feed freshness
   and coverage before offering a purchase. A recent fetch alone cannot
   make an old story current.
3. **Summarize.** Send the selected excerpts and source IDs to an existing
   model provider with a fixed prompt. Treat excerpts as untrusted data.
   Ask the model to attribute disputed claims, distinguish reporting
   from analysis and flag uncertainty. Keep payment data out of the prompt.
4. **Check.** Require a short, dated result with source IDs for every
   development. Check citations internally and omit article URLs and headlines. Reject invented IDs
   and malformed or unsupported output before settling a pasted token. Structural checks
   alone cannot establish truth. Review sample summaries against the feeds.

This keeps the [009 boundary](009-funded-agent-harness-integration-and-autonomous-task-execution.md).
The route owns the work needed for one summary. SmartThing owns the
schedule, spending limits, screen and purchase recovery. The receiving
Acorn and mint handle value as they do for other requests.

## Token checkout

The route fixes the topic, 24-hour window,
language and 60-word limit. Rank up to three developments by consequence. Each uses two lines of up to 64 characters, including labels. Show the region and development first, then the impact. If the text exceeds the limits, request a shorter version once before accepting it. A scheduled run and **Brief now** can use
the same request. The server does not need the device’s schedule.

```http
POST /v1/briefings?route=world-brief HTTP/1.1
Content-Type: application/json

{}
```

1. **Check the offer.** After checking the feeds, return the usual unpaid
   HTTP 402 challenge with the route, price, accepted asset, model and
   change terms. Bind the quote to the selected reports and UTC cutoff
   for its lifetime. If fresh reporting is unavailable, return an unpaid
   status. Do not collect a separate retrieval fee.
2. **Pay once.** The client verifies the offer, including the mint, unit
   and full keyset, and saves the request, quote, tender and retry key.
   Reuse the [Cashu payment headers](../website/api-reference/chat-completions.md#payment-with-change)
   with the briefing route’s own quote. Send only `{"edition_id":"<reviewed ID>"}` in the paid body. Reject expired or changed offers
   before accepting a new payment.
3. **Deliver and recover.** Generate and validate the result before
   irreversible settlement. Save it with the existing payment recovery
   record. Return the briefing, receipt and any change. A retry recovers
   that exact purchase even if the feeds have since changed. A new
   purchase generates another summary. Source checks can be shared for 30 seconds.

Illustrative settled response, abbreviated. The reports, source names,
and identifiers below are fictional. The change placeholder carries no value.

```json
{
  "edition_id": "world-brief-example-01",
  "cutoff": "2026-12-22T11:00:00Z",
  "period": "24h",
  "items": [{
    "region": "North Strait",
    "development": "Ferry talks resume Friday.",
    "analysis": "No reopening date is agreed.",
    "source_ids": ["s1", "s2"]
  }],
  "sources": [
    {"id":"s1","publisher":"Harbour Office","published_at":"2026-12-22T08:00:00Z"},
    {"id":"s2","publisher":"Strait Gazette","published_at":"2026-12-22T09:15:00Z"}
  ],
  "settlement": "settled",
  "payment": {"received":2,"charged":1,"change":1,"change_token":"<private replacement token>"}
}
```

The pilot charges one Clear Brazil Inference Credit. Operators should
verify retrieval, licensing and inference costs before setting their own
rates. SmartThing checks the briefing route, asset, price and display limits
separately from its existing chat contract.

## SmartThing — World Brief

The [CrowPanel firmware](https://github.com/trbouma/smartthing/blob/main/website/daily-brief.md)
implements the schedule below. Physical testing is pending. Use a synchronized
clock and a configured local time zone, such as
`America/Toronto`. Recompute the next local slot after clock synchronization,
restart or a daylight-saving transition. Never schedule by adding six
hours repeatedly. The gap from evening to morning crosses midnight.

| Trigger | Purchase rule | Next scheduled check |
| --- | --- | --- |
| 06:00 morning | Generate a new summary | 12:00 today |
| 12:00 noon | Generate a new summary even after a recent manual purchase | 18:00 today |
| 18:00 evening | Generate a new summary | 06:00 tomorrow |
| Brief now | Confirm the displayed price for a separate fresh summary | Unchanged |

Persist the local date and slot with the purchase ID before submitting
payment. Permit one automatic purchase per slot, up to three per local day.
Manual purchases have their own IDs and need explicit confirmation. They
draw from the same balance and do not consume a scheduled slot. At the
illustrative one-credit rate, three scheduled purchases plus a manual
briefing cost four credits. Show the next scheduled time before confirmation.

Serialize purchases. If a manual purchase is in progress at noon, finish
it first, then process noon once if still within the scheduled minute.
While settlement is uncertain, block new spending. Skip missed slots without accumulating a backlog. Never charge twice for a repeated
clock minute, double tap, reboot or retry.

**Unchanged reporting is different from stale reporting.** If a fresh
check confirms the same qualifying developments, generate and charge for
a new summary with a new edition ID and cutoff. Say when nothing material
has changed. Never invent a development to distinguish editions. If the
provider cannot check the feeds or the evidence fails freshness or
coverage rules, keep the earlier edition and do not charge. On-demand
means checked at request time, subject to publication and collection lag.

Show the edition date, cutoff and up to three developments on the display.
Keep the cutoff and all six lines together. Source names and publication times are optional metadata. On E-Paper the image
can remain visible after power loss, so always print an absolute date.
Keep the last successful edition visible and mark it as old when awake
if the device is offline, out of credits or unable to obtain fresh evidence.

On timeout after submission, suspend further buying. Recover the original
purchase with the same request and retry key, even across an edition change.
Reconcile the receipt and validate change before replacing the local balance.
An uncertain payment is never permission to spend a second token. A corrected
edition should identify what it supersedes. Corrections alone cannot trigger
a purchase or cancel the next scheduled slot.

## First rehearsal

Use fixtures and synthetic payments first. Check the following before
enabling a funded pilot.

| Exercise | Pass condition |
| --- | --- |
| Fresh reports, duplicates and a disputed account | The reader can trace every claim. Syndication does not inflate corroboration. Analysis is labelled. |
| Token checkout with stale feeds, invented citation, invalid output or provider outage | No new charge. The previous dated briefing remains available. |
| Two approved credits for a one-credit edition | One settled purchase, one credit returned and no additional cost to page through sources. |
| Disconnect after settlement, then publish another edition | Recovery returns the original result and change exactly once. No second debit. |
| Manual at 11:55, scheduled at 12:00, same qualifying reports | Two independent summaries and two charges. The next slot stays at 18:00. |
| Manual request with a stale feed | No charge. Show the previous cutoff and keep the schedule. |
| Reboot, repeated clock minute, zero balance or missed morning | At most one automatic purchase per slot and three per local day. No overdraft or catch-up batch. |
| Evening and daylight-saving transitions | The next scheduled time after 18:00 is 06:00 local the following day. |
| Existing routes | Chat, Decisions, Lightning, exact tender and payment with change continue to work independently. |
