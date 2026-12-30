---
title: Prepaid Generative Media
description: See how Claude Sonnet 4.6 called GPT Image 2 from Goose Desktop using one Clear402 Session API Key and one prepaid balance.
---

# 032 — Prepaid Generative Media

**One prepaid balance paid for the conversation and the illustration.**

In a live test, we asked Claude Sonnet 4.6 in Goose Desktop for a vintage
travel poster of a snowy Canadian village at dusk. A moment later, the
illustration opened in macOS Preview. We stayed in the same chat and used
the same Clear402 Session API Key throughout.

## How Claude called an illustrator

1. **Claude handled the conversation.** It used a tool called Clear402 Images.
   Goose Desktop supports tools through the Model Context Protocol (MCP),
   so we could add image generation without modifying Goose.
2. **We approved the purchase.** The extension checked the balance and
   price using the key Goose already had. The Mac asked us to approve
   a maximum of **5,000 Inference Credits** for one image.
3. **GPT Image 2 made the poster.** Clear402 reached both models through
   OpenRouter. The image cost **4,900 Inference Credits**. The unused
   100 credits stayed available for other work.

Claude’s chat calls drew from the same balance at their own rate.
The 4,900 credits covered the illustration alone.

## Why the picture opened in Preview

In our first test, Goose saved a picture of a canoe, then tried to send the
entire image back to Claude. The request was too large. Goose kept trying
to shorten the conversation even though the picture was already paid for.

For the village poster, Preview displayed the picture and Claude received
a file path and receipt. The conversation finished normally. If Preview
ever fails to open, you can open the saved file yourself without buying
the image again.

[Set up Clear402 Images for Goose Desktop](https://github.com/trbouma/clear402/tree/main/extensions/goose-images){ .md-button }

## Another example — Taskwell Image Wizard

**Could the credits that helped you plan a barbecue also pay for its poster?**

Imagine you’ve used Taskwell to plan the menu and organize volunteers.
You have 12,000 Inference Credits left. You still need something to
share with the neighbourhood.

The **Taskwell Image Wizard** lets you spend some of that
balance on a picture. Clear402’s [image API pilot](api-reference/images.md)
supports a fixed price or a metered rate. The examples below show how
the two offers affect your balance.

## Ask for a poster

> Make a square poster for a neighbourhood barbecue. Show a picnic
> table under maple trees in warm summer colours. Leave room at the
> top for a headline.

Before you approve, you see who will make the image, which balance
will pay, how long you can download it and what it will cost.

| Your order | Example |
| --- | ---: |
| One square image | 1,024 × 1,024 pixels |
| Fixed price | 5,000 Inference Credits |
| Balance after delivery | **7,000 Inference Credits** |

Taskwell shows a preview, a download button and a receipt.
Clear402 handles payment through your existing prepaid session.
You wouldn’t need a separate account with the image provider.

## Download again or make another version?

**Your connection drops.** Reopen the completed Taskwell during the
download window to collect the same poster. You’ve already paid for
it. You still have **7,000 credits**.

**You want a different look.** Choose **Continue Taskwell** and ask
for a twilight scene with strings of lights. The Wizard shows
the new price before you decide. At the same example price, a second
poster would leave **2,000 credits**. You could compare both versions.

The pilot makes each picture from words. To keep the exact
same scene and edit just one detail, you’d need a model that accepts
the original picture as well.

## What if the provider charges by output?

With the same 12,000 credits, imagine a metered offer of **25 credits
per output token**, free input and a 5,000-credit ceiling. An image with
99 input tokens and 196 output tokens costs **4,900 credits**. You keep
**7,100 credits**. Taskwell shows the counts and charge on your receipt.

A provider can adjust how much a credit buys by changing the rate on a
future offer. At 20 credits per output token, the same usage would cost
3,920 credits. Your existing balance stays in the same units. A purchase
already underway keeps the rate you approved.

## One balance, different kinds of work

A provider could offer writing by the token, illustrations by the
image and short videos by the second. Each service would specify the
credits it accepts and its price. You could use the same prepaid
balance wherever that credit is accepted.

[How a prepaid session works](milestone-029.md){ .md-button }
[Read the 032 brief](https://github.com/trbouma/clear402/blob/main/docs/032-prepaid-generative-media.md){ .md-button }
