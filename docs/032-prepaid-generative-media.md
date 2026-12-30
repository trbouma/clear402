# 032 — Prepaid Generative Media

**Status** — Clear402 has an opt-in [image API pilot](../website/api-reference/images.md) tested with a simulated OpenRouter endpoint and synthetic credits. It is disabled by default. Taskwell Image Wizard is the first client. Fixed and metered offers are supported. The pricing examples are illustrative.

[Visitor overview](../website/milestone-032.md) · [Session API Keys](029-ecash-backed-ephemeral-api-sessions.md) · [Usage-based settlement](019-metered-inference-and-usage-based-settlement.md) · [Cost of successful work](030-the-economics-of-successful-task-completion.md)

## Decision

Let an inference provider sell a defined media result against the same prepaid balance a customer uses for text. Start with one image from a text prompt, at a fixed whole-credit price for a specified size and quality. The buyer can judge the cost before generation. The provider can measure what it costs to deliver that result.

Use an existing Clear402 Inference Session for the pilot. Each session retains its single credit identity. A provider decides which identities it accepts and how many units of each it charges. Adding an image offer grants no new withdrawal authority to the client.

## First reference example — Taskwell Image Wizard

A volunteer has already used Taskwell to plan a neighbourhood barbecue. She wants a poster for the event and has 12,000 Inference Credits remaining. She selects **Image Wizard** and enters a short brief.

> Make a square poster for a neighbourhood barbecue. Show a picnic table under maple trees in warm summer colours. Leave room at the top for a headline.

The Wizard would show the model, provider, dimensions, quality, quantity, credit identity, price and download window before approval. For this example, one 1,024 × 1,024 image costs **5,000 Inference Credits**. These figures illustrate the accounting. They are neither a provider quote nor a measured cost.

| Event | Settled charge for this event | Remaining balance after settlement |
| --- | ---: | ---: |
| Review the offer | 0 | 12,000 |
| Receive the first poster | 5,000 | 7,000 |
| Reopen the same result after a lost connection | 0 | 7,000 |
| Approve and receive a second version in a different palette | 5,000 | 2,000 |

These are settled balances. While a purchase is pending, Clear402 may reserve the entire underlying token. The interface should show the agreed price separately from the amount temporarily unavailable.

**Continue Taskwell** would preserve the first version and its receipt. In the text-only input pilot, a revision generates a new image from the revised brief. It cannot guarantee the same composition. Editing the original pixels would require a separately advertised reference-image capability and permission to send that image to the selected provider.

## Proposed service contract

| Stage | Responsibility |
| --- | --- |
| Discover | Clear402 advertises image generation through `/info`. The authenticated catalogue returns compatible offers for the session. Taskwell shows the Wizard only when an eligible offer exists and identifies which balance can pay. |
| Quote | Bind the offer version, model, provider, credit identity, dimensions, quality, output format, image count and total price. Recheck availability and funds at submission. A changed price requires fresh approval. |
| Submit | Taskwell persists a request identifier before sending the approved request to the pilot `POST /v1/images/generations` route. Clear402 authenticates the Session API Key, checks the spending ceiling and records the reservation before contacting the upstream provider. |
| Generate | Clear402 holds the upstream credential. It submits one bounded request, records the provider request ID when available and checks the returned image count, media type, dimensions, byte limit and decodability. |
| Settle | Stage the validated image privately and durably before committing the charge. Link the settlement, receipt and result identifier so retries can finish delivery without a second purchase. Keep remaining credits in the session. |
| Deliver | Taskwell displays a preview, a download action and a receipt for the saved version. Authorize retrieval against the original purchase. Disclose when the image expires and retain receipt metadata separately. |

Use the existing session authorization, reservation and recovery rules. Media needs its own result handling because a text completion replay contains a message, while an image purchase must also recover the file. Keep image bytes, prompts, secrets and download credentials out of logs. Do not put bearer credentials in image URLs. Limit the pilot to a safe raster format and bounded output size.

## Pilot decisions

Use GPT Image 2 via OpenRouter at low quality and a fixed square size. The
operator explicitly sets the price. An authenticated image catalogue keeps
the offer separate from chat model discovery. The session must hold Clear
Brazil Inference Credits. A versioned offer and a required idempotency key
bind the purchase to the reviewed settings and prompt.

Clear402 stores an encrypted PNG alongside the payment intent before
submitting proofs. Successful settlement gives the client 24 hours to
retrieve the same bytes by repeating the original request while the session
remains open. Save the image before closing. A failed or interrupted
generation without a staged result cannot be replayed upstream. Clear402
checks that the proofs are unspent before releasing this reservation.
An upstream charge for a lost response is an operator risk.

## Purchasing power by market

A provider can choose which credits to accept for each service and how
much output one unit buys. For example, a community programme could issue
a distinct credit with a sponsored rate for the same model offered to
commercial customers. The rate applies to a particular model and credit
identity. It does not establish a market exchange rate between credits.

The image pilot accepts only Clear Brazil Inference Credits. It offers
one pricing mode at a time. At 25 million credits per million output
tokens, 196 output tokens cost 4,900 credits with free input. With a
5,000-credit ceiling, the operator bears costs above 200 output tokens.
Clear402 saves validated counts with the encrypted image. Recovery uses
the original terms even if the current offer has changed. Missing or
inconsistent usage cannot trigger a metered charge. See the
[operator settings](../website/api-reference/images.md#operator-configuration).

## Recovery and acceptance tests

| Situation | Required outcome |
| --- | --- |
| The client repeats the same approved request | Return the existing outcome or pending state. Reject reuse of the identifier with changed inputs. |
| The provider times out after submission | Preserve the reservation and reconcile the original operation. Avoid automatic regeneration when upstream acceptance is unknown. |
| The provider definitively refuses the request or returns an unusable image | Resolve any outstanding settlement and release the reservation once zero buyer charge is verified. Record any upstream expense separately. |
| The client disconnects after settlement | Retrieve the same file and receipt within the download window. Verify identical file bytes and one charge across a restart. |
| The download window expires | Keep the receipt, explain that the file has expired and require explicit approval for another generation. |
| A different user requests the file | Deny access even when the requester knows the result identifier. |

Test each case with synthetic credits before a live pilot. Also verify that a session with insufficient funds cannot dispatch work, that closing during generation respects pending settlement, and that existing text inference and refunds remain unchanged.

## Provider economics and future offers

[OpenRouter's image API](https://openrouter.ai/docs/guides/overview/multimodal/image-generation) exposes models and endpoint prices that may depend on images, megapixels or tokens. Select one endpoint and fix its generation settings before setting the retail rate. Bound the prompt and disable unapproved substitutions. Absorb any upstream overrun on an accepted fixed quote.

Measure the upstream cost of all attempts, including failures, plus storage and delivery. Compare that total with the number of usable results and credits collected. A poster that requires two paid versions costs the buyer 10,000 credits in this example. Track that alongside the price of a single image. Record the agreed credit rate separately from the provider's actual cost.

Later offers could include image editing priced by size and reference count, [speech](https://openrouter.ai/docs/guides/overview/multimodal/overview) priced by a declared unit such as characters, and [video](https://openrouter.ai/docs/guides/overview/multimodal/video-generation) priced by duration and resolution. Video needs durable job tracking across submission, polling and download. Validate the one-image purchase and recovery path before introducing those additional workflows.
