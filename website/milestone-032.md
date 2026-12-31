---
title: Prepaid Generative Media
description: See how Clear402 priced a Recraft V4 vector illustration at 573 Inference Credits and how Goose Desktop paid for chat and a poster from one balance.
---

# 032 — Prepaid Generative Media

**How much should a picture cost when the image provider gives you no token count?** In a live test, Clear402 measured the file Recraft V4 delivered. The canoe below cost **573 Inference Credits**.

![Red canoe on teal water under a golden sun](assets/032-recraft-canoe.svg){ width="320" }

[Open the original SVG](assets/032-recraft-canoe.svg)

## How Clear402 calculated the charge

We ordered one illustration through the Clear402 API with an existing Session API Key. Cheaper Inference bills per image. Clear402 offered us a price based on the contents of the finished file, with a maximum of **1,000 credits**.

An SVG is a text file that describes shapes. Anyone with the original file and the same counting tool can check the bill.

1. **Count the text.** Clear402 used the Qwen3 tokenizer to divide the SVG into 5,721 pieces called tokens. It counted the six paths, spacing and embedded information about the image’s origin. The prompt was free.
2. **Apply the rate.** At 100,000 Inference Credits per million SVG tokens, one credit buys ten tokens. Dividing 5,721 by ten gives 572.1.
3. **Round up once.** The charge came to **573 credits**, below the 1,000-credit cap. We checked the original file against the receipt and got the same count.

| Session balance | Inference Credits |
| --- | ---: |
| Available before purchase | 80,548 |
| Charged for the SVG | 573 |
| Available after settlement | **79,975** |
| Still reserved | 0 |

The request took 14.4 seconds. The count measures how much text describes the drawing. Two files can look identical and cost different amounts if one contains more detail or metadata.

[How to verify the SVG charge](https://github.com/trbouma/clear402/blob/main/docs/032-prepaid-generative-media.md#reproduce-the-charge)

## A different way to price a poster

For GPT Image 2, Clear402 used the output token count supplied by the provider. We tested this through Goose Desktop.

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
