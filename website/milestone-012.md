---
title: Pay-Per-Briefing Intelligence Services
description: How Clear402 could offer a sourced news briefing alongside direct model access, with one price per summary.
---

# Pay-Per-Briefing Intelligence Services

**012 · World Brief pilot · CrowPanel hardware verification pending**

**What does a briefing add to an AI answer?** Suppose you want to know
whether a ferry crossing is reopening. With direct model access, you can
find the latest notices, paste them into a chat and ask for a summary.
With a briefing, the provider does that work for you.

Clear402 could offer both on the same rate sheet. A briefing is a
**value-added, pay-per-use inference service**. One price covers finding
the reporting, preparing the question and delivering a dated answer
with sources. The same AI model could do both jobs.

| Choose | What you get |
| --- | --- |
| [Direct inference](api-reference/chat-completions.md) | An answer to a prompt you supply |
| [Decision](milestone-011.md) | A structured assessment of a situation you describe |
| [World Brief](api-reference/briefings.md) | A summary based on current reports the provider selects and checks |

A provider could charge more for a briefing to cover the extra work.
You would see the price before paying, and you could reread the briefing for free.

## Buy one briefing

On a gateway with the pilot enabled, select **Briefings**. Check the price,
how many recent reports are available and when the reporting window ends.
Paste a Clear token and save any change. Or choose **Pay with OakGate**
and scan the QR code. QR payment comes first, so keep the checkout
reference if generation fails. Token payments settle after validation.

Read up to three developments in order of importance, each followed by its likely impact. The brief fits 60 words and contains no article links. If no recent reports qualify, the page
offers no checkout.

## The Daily Brief

Imagine a SmartThing display beside the coffee pot. It would buy a fresh
geopolitical summary at **6 AM, noon and 6 PM** local time. Press
**Brief now** to check the latest reports and approve an extra purchase
without moving the next scheduled edition.

> **Tuesday, 22 December · 06:00 Toronto**<br>
> *Illustrative edition. The place, events and sources are fictional.*
>
> **North Strait · Ferry talks resume Friday.**<br>
> Impact: No reopening date is agreed.<br>
> **East Harbour · Customs extends inspections to all ships.**<br>
> Impact: Perishable cargo faces longer delays.<br>
> **South Coast · Parliament votes on fuel aid tomorrow.**<br>
> Impact: Ferry operators still lack funding for winter.

The first line tells a minister what changed. The second flags the
consequence or the decision still pending. A date for talks is easy
to mistake for a date to reopen.

## What would one day cost?

Suppose you send ten Inference Credits from your OakGate wallet to
[SmartThing](https://smartthing.safebox.dev/) over Bluetooth. Here is one
day at an illustrative price of **one credit per briefing**.

| Local time | What happens | Credits left |
| --- | --- | ---: |
| 6:00 AM | The morning edition arrives. | 9 |
| 11:55 AM | You confirm **Brief now** to check the latest ferry news. | 8 |
| Noon | The device buys a new summary as scheduled, even though the talks have not advanced. | 7 |
| 12:15 PM | You reread the briefing for free. | 7 |
| 6:00 PM | The evening edition arrives. The next one is due at 6 AM tomorrow. | 6 |

The three scheduled editions cost three credits. Your extra request costs
one more. A fresh check can confirm that nothing has changed. If the
provider cannot get current reporting, the device keeps the last dated
edition and skips the charge. The cutoff shows how current the news is.

At zero credits, automatic purchases stop. You choose whether to top up.

## Behind the screen

A small feed reader inside Clear402 checks selected news
feeds, skips repeated links and headlines, and gives Mistral Small short excerpts
from the past 24 hours. Clear402 matches the answer’s citations to
the original reports and returns the summary with any change.

SmartThing saves the edition ID and payment details before sending a
token. If Wi-Fi drops, **Resume purchase** requests the same edition
with the original payment. New purchases pause until the device can
confirm the outcome.

## What works today?

[SmartThing already buys AI responses and keeps the change](https://smartthing.safebox.dev/milestone-001/).
Clear402 has also [sold a structured assessment](milestone-011.md).
The [live World Brief checkout](https://compute.safebox.dev/briefings) charges one Clear Brazil Inference Credit. The [API](api-reference/briefings.md) is opt-in for other deployments. SmartThing’s CrowPanel firmware supports scheduled purchases and awaits physical testing.

[013 · Intelligence Credits](milestone-013.md) explores how a separate credit program could fund specialist assessments alongside scheduled updates.

The same approach could let a farm buy a morning conditions report or a
community display purchase a digest of local announcements. Each provider
would choose its sources and set its own terms.

[Read the technical design](https://github.com/trbouma/clear402/blob/main/docs/012-pay-per-briefing-intelligence-services.md){ .md-button .md-button--primary }
[Visit SmartThing](https://smartthing.safebox.dev/){ .md-button }

[How applications and Clear402 share responsibility](milestone-009.md) · [Explore the current API](api-reference/overview.md)
