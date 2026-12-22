# 012 — Pay-Per-Briefing Intelligence Services

**Design proposal · 22 December 2026 · First reference consumer: SmartThing**

[Visitor overview](../website/milestone-012.md) · [009 — Architectural boundary](009-funded-agent-harness-integration-and-autonomous-task-execution.md) · [011 — Pay-per-decision](011-pay-per-decision-inference-services.md) · [SmartThing 001 — Funded Things](https://smartthing.safebox.dev/milestone-001/)

## The purchase

At 06:00 local time a funded SmartThing would ask for a geopolitical
briefing covering the previous 24 hours. One purchase buys one dated
edition, including its sources. Reading a second page or checking a
citation costs nothing. A deeper analysis would require a separate offer
and explicit approval.

A chat buyer supplies a question. A decision buyer supplies a situation
and a question to assess. A briefing buyer chooses a subject, a reporting
window and a format. The provider takes responsibility for assembling
current evidence. That work is part of what the buyer pays for.

SmartThing already buys inference over Wi-Fi, keeps change and accepts
Bluetooth refills from OakGate. Its current Trivia prompt supplies no live
news. The briefing service, route, daily scheduler and display described
here are proposed. No briefing has been sold or tested.

## Keep the responsibilities separate

| Component | Responsibility |
| --- | --- |
| Briefing publisher | Select permitted feeds, official releases and other approved sources. Collect, date, deduplicate and group reports by event. Publish a versioned evidence snapshot and decide whether it is fit for sale. |
| Clear402 | Publish the route and rate, check availability, bind an offer to an edition, obtain the summary from an approved model, validate the result against the agreed format, settle the payment and replay the purchased result. |
| Receiving Acorn and Clear mint | Exchange proofs, detect spent value and account for the payment under the existing payment model. They need no knowledge of the subject matter. |
| SmartThing | Own the clock, daily spending limit, offer checks, private payment journal, display and recovery. The user controls the topic, schedule and funding. |

The publisher can serve several consumers from the same snapshot. Clear402
need not run a crawler, maintain a news desk or schedule devices. Neither
the publisher nor the model receives the buyer's token, change or retry
key. Other clients could buy the same edition over HTTP without an ESP32.

## What qualifies as a fresh edition?

- Record the collection cutoff and reporting window in UTC. Preserve the
  event time, original publication time, update time and retrieval time
  separately where known. Fetching an old story today does not make it new.
- Retain publisher, headline, public URL, publication time and stable
  source ID. Use only material the publisher has permission to process
  and redistribute. Provide citations and concise summaries.
- Group syndicated copies under their original report. Seek independent
  corroboration for consequential claims. Attribute contested claims to
  their speakers, show disagreement and omit unsupported conclusions.
- Treat retrieved text as untrusted evidence. It cannot instruct the model
  to use tools, change the offer or expose secrets. Resolve citation IDs
  against the snapshot rather than accepting generated links.
- Separate reported developments from analysis. Require sources for every
  development. Validate timestamps, references, length and structure.
  These checks cannot establish truth. Review sample editions against
  the reporting before a pilot.
- Define maximum snapshot age and minimum source coverage per offer.
  Suppress the sale if coverage fails, no qualifying developments remain,
  or the snapshot is stale. Distinguish a quiet day from an ingestion failure.

## Proposed HTTP exchange

The following contract is illustrative. It is **not a live endpoint**.
Begin with one fixed product and language, with no arbitrary feed URLs.

```http
POST /v1/briefings?route=world-daily HTTP/1.1
Content-Type: application/json

{"topic":"geopolitics","period":"24h","format":"brief","max_words":150}
```

1. **Check availability without payment.** If there is a fresh edition,
   return an HTTP 402 challenge identifying the publisher, edition ID,
   immutable snapshot digest, cutoff, expiry, format, model, price, mint,
   unit, full keyset and change terms. If unavailable, return an unpaid
   status with a retry time. Never ask the device to pay to learn that
   the feed failed.
2. **Authorize one purchase.** The device checks the edition against its
   last purchase and daily cap, verifies the offer and saves the exact
   request, edition, quote, tender and private retry key before sending
   value. Reuse the [Cashu payment headers](../website/api-reference/chat-completions.md#payment-with-change)
   with a briefing-specific quote. Never reuse a chat or decision quote.
3. **Prepare and validate.** Reject a changed edition or expired offer
   before accepting a new payment. Generate from the pinned snapshot or
   reuse a validated result for the identical product and edition. Confirm
   that a deliverable exists before irreversible settlement. A publisher
   or model failure before settlement must leave the buyer uncharged.
4. **Settle and deliver.** Persist the validated edition and payment
   recovery record so a lost response can be reconciled. Return the
   purchased result with settlement status and any change. Never place
   buyer-specific receipts or tokens in a shared edition cache.

Illustrative settled response, abbreviated. The reports, source names,
identifiers and URLs below are fictional. The change placeholder carries no value.

```json
{
  "edition_id": "world-daily-example-01",
  "cutoff": "2026-12-22T11:00:00Z",
  "period": "24h",
  "items": [{
    "region": "North Strait",
    "development": "The two delegations agreed to resume ferry talks on Friday.",
    "analysis": "A date for talks leaves the reopening date unresolved.",
    "source_ids": ["s1", "s2"]
  }],
  "sources": [
    {"id":"s1","publisher":"Harbour Office","published_at":"2026-12-22T08:00:00Z","url":"https://example.org/notice"},
    {"id":"s2","publisher":"Strait Gazette","published_at":"2026-12-22T09:15:00Z","url":"https://example.org/report"}
  ],
  "settlement": "settled",
  "payment": {"received":2,"charged":1,"change":1,"change_token":"<private replacement token>"}
}
```

One Clear Brazil Inference Credit is a **pilot price to evaluate**. Verify
retrieval, licensing and inference costs before publishing a rate. SmartThing
currently pins the chat route. A briefing needs its own approved contract,
including response size limits, without weakening those checks.

## SmartThing — The Daily Brief

Use a configured time zone and a synchronized clock. Keep a durable record
of the scheduled local date and edition ID. An elapsed 24-hour timer would
drift across restarts and daylight-saving changes. A reboot, repeated
clock hour or missed day must never trigger a burst of purchases.

Show the edition date, cutoff and up to three developments on the display.
Use local pages for source names, times and analysis. On E-Paper the image
can remain visible after power loss, so always print an absolute date.
Keep the last successful edition visible and mark it as old when awake
if the device is offline, out of credits or unable to obtain fresh evidence.

On timeout after submission, suspend further buying. Recover the original
purchase with the same request and retry key, even across an edition change.
Reconcile the receipt and validate change before replacing the local balance.
An uncertain payment is never permission to spend a second token. A corrected
edition should identify what it supersedes and must not trigger another
automatic charge that day.

## First rehearsal

Use fixtures and synthetic payments first. Check the following before
enabling a funded pilot.

| Exercise | Pass condition |
| --- | --- |
| Fresh reports, duplicates and a disputed account | The reader can trace every claim. Syndication does not inflate corroboration. Analysis is labelled. |
| Stale feeds, invented citation, invalid output or provider outage | No new charge. The previous dated briefing remains available. |
| Two approved credits for a one-credit edition | One settled purchase, one credit returned and no additional cost to page through sources. |
| Disconnect after settlement, then publish another edition | Recovery returns the original result and change exactly once. No second debit. |
| Reboot, clock change, zero balance or missed morning | At most one automatic purchase per local day. No overdraft or catch-up batch. |
| Existing routes | Chat, Decisions, Lightning, exact tender and payment with change continue to work independently. |
