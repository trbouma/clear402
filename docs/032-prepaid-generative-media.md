# 032 — Prepaid Generative Media

**Status** — Recraft V4 delivered a native SVG through the session API for **573 Inference Credits**. Live PNG generation demonstrated with Goose Desktop and the [Clear402 Images MCP extension](../extensions/goose-images/README.md). Taskwell Image Wizard was the first client. The opt-in [image API pilot](../website/api-reference/images.md) supports fixed and metered offers and remains disabled by default.

[Visitor overview](../website/milestone-032.md) · [Prepaid Keys](029-ecash-backed-ephemeral-api-sessions.md) · [Usage-based settlement](019-metered-inference-and-usage-based-settlement.md) · [Cost of successful work](030-the-economics-of-successful-task-completion.md)

## Decision

Let an inference provider sell a defined media result against the same prepaid balance a customer uses for text. Quote either a fixed whole-credit price or a metered rate with a charge ceiling for one image of a specified size and quality. The buyer can judge the cost before generation. The provider can measure what it costs to deliver that result.

Use an existing Clear402 Inference Session for the pilot. Each session retains its single credit identity. A provider decides which identities it accepts and how many units of each it charges. Adding an image offer grants no new withdrawal authority to the client.

## Live test — metering the delivered Recraft V4 SVG

An existing Prepaid Key paid **573 Clear Brazil Inference Credits** for a red canoe emblem. We ordered directly through Clear402 using `cheaperinference://recraft-v4`. The request returned HTTP 200 in 14.4 seconds, including settlement.

Cheaper Inference bills Recraft per image. Its upstream test reported zero input, output and image tokens. Clear402 therefore offered a separate unit the buyer could verify from the file. An **SVG token** is a unit of the delivered SVG text measured with the tokenizer specified in the offer. It measures file content, including provenance metadata, and says nothing about the model’s internal computation.

| Step | Live observation |
| --- | --- |
| Discover | `GET /info` advertised `services.vectors`. The authenticated `GET /v1/images/models?format=svg` returned a `metered-svg-v1` offer at 100,000 credits per million SVG tokens, free input and a 1,000-credit cap. |
| Authorize | The session had 80,548 available and zero reserved. The client saved the approved rate version and an idempotency key for one `POST /v1/images/generations` request. |
| Validate | Clear402 accepted a 1,024 × 1,024 native SVG with six paths. The decoded file contained 8,226 bytes. |
| Measure | The pinned Qwen3 tokenizer counted **5,721 tokens** in the original UTF-8 text, including whitespace and C2PA metadata. The count excludes special tokens and the Base64 transport wrapper. |
| Settle | The receipt recorded **573 charged**. A fresh balance check confirmed **79,975 available** and **0 reserved**. |

### Reproduce the charge

Download the [original canoe SVG](../website/assets/032-recraft-canoe.svg). Verify its SHA-256 against the receipt digest below before opening it in an editor. Reformatting the XML or removing metadata can change the count even when the image looks identical.

- File SHA-256 — `b36af208ffb32cdd524c08542441ea902acdc616ad9ce67aca8d1e71b81ba88b`
- [Qwen3 tokenizer](../clear402/qwen3_data/tokenizer.json.gz) SHA-256 after decompression — `aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4`

Running this from the Clear402 repository with the project dependencies installed reproduces the independent client check.

```python
from pathlib import Path
from clear402.qwen3 import tokenizer

raw = Path("website/assets/032-recraft-canoe.svg").read_bytes()
count = len(tokenizer().encode(raw.decode("utf-8"), add_special_tokens=False).ids)
charge = min(1_000, (count * 100_000 + 999_999) // 1_000_000)
assert (count, charge) == (5_721, 573)
```

The client matched the file digest and count against `receipt.sha256` and `receipt.usage.svg_tokens`. The calculation gives 572.1 credits before rounding. Round up once, then apply the ceiling. The 427 credits below the ceiling stayed in the session. The operator still pays the upstream per-image cost, so shorter SVGs can earn fewer credits for the same expense.

<a id="live-test--one-session-api-key-for-chat-and-image-generation"></a>

## Live test — one Prepaid Key for chat and image generation

A user asked **Claude Sonnet 4.6** in an unmodified Goose Desktop client to create a vintage travel poster of a snowy Canadian village at dusk. Claude called the **Clear402 Images** extension through the Model Context Protocol (MCP). **GPT Image 2** generated the illustration. The PNG opened in macOS Preview and Goose completed the conversation without the earlier context error.

Goose supplied its existing Clear402 Prepaid Key to the extension by referencing the provider’s saved credential. Both requests used the same Clear Brazil Inference Credit balance. Clear402 held the upstream OpenRouter credentials. The extension needed no Recovery Key.

| Step | What happened |
| --- | --- |
| Chat | Goose sent the conversation to Claude through `POST /v1/chat/completions`. Claude chose the image tool. |
| Discovery | `image_offer` checked `GET /v1/session/balance` and `GET /v1/images/models` for the same key. The image offer was separate from the chat model list. |
| Approval | The user approved a maximum of **5,000 Inference Credits** on the Mac. The extension saved the request and rate version in its encrypted local journal before submission. |
| Purchase | `generate_image` called `POST /v1/images/generations` with an idempotency key. Clear402 settled the image at **4,900 Inference Credits** and kept the change in the session. |
| Delivery | The extension verified the receipt, image digest and PNG dimensions, saved the file locally and asked Preview to open it. Claude received the path and receipt details as text. |

The metered offer charged 25 credits per output token with free input. The image receipt therefore corresponds to **196 output tokens × 25 = 4,900 credits**, 100 below the ceiling. Claude’s chat calls were metered separately against the same balance. The image receipt alone does not give the cost of the entire conversation.

### Why delivery mattered

The first test produced and settled a canoe illustration. Goose then used `read_image` to put the PNG into the conversation. The proxy rejected three requests of about 2 MB each. Goose reported a context-length error and tried to compact the conversation. The image was already on disk.

For the village test, the extension opened the saved PNG in Preview and instructed Goose to keep the file out of the conversation. The follow-up request contained no encoded PNG. This is client guidance. Goose still has independent tools that can read a file if asked.

Preview runs after settlement. If it cannot open the file, the user can open the saved path manually. For an interrupted purchase, `recover_image` reuses the original key, request identifier, prompt and rate version. A new variant is a separate purchase. We tested lost-response recovery and Preview launch failures with synthetic credits.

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

## Image service contract

| Stage | Responsibility |
| --- | --- |
| Discover | Clear402 advertises image generation through `/info`. The authenticated catalogue returns compatible offers for the session. Taskwell shows the Wizard only when an eligible offer exists and identifies which balance can pay. |
| Quote | Bind the offer version, model, provider, credit identity, dimensions, quality, output format, image count and fixed price or metered rate and ceiling. Recheck availability and funds at submission. A changed price requires fresh approval. |
| Submit | Taskwell persists a request identifier before sending the approved request to the pilot `POST /v1/images/generations` route. Clear402 authenticates the Prepaid Key, checks the spending ceiling and records the reservation before contacting the upstream provider. |
| Generate | Clear402 holds the upstream credential. It submits one bounded request, records the provider request ID when available and checks the returned image count, media type, dimensions, byte limit and decodability. |
| Settle | Stage the validated image privately and durably before committing the charge. Link the settlement, receipt and result identifier so retries can finish delivery without a second purchase. Keep remaining credits in the session. |
| Deliver | Taskwell displays a preview, a download action and a receipt for the saved version. Authorize retrieval against the original purchase. Disclose when the image expires and retain receipt metadata separately. |

Use the existing session authorization, reservation and recovery rules. Media needs its own result handling because a text completion replay contains a message, while an image purchase must also recover the file. Keep image bytes, prompts, secrets and download credentials out of logs. Do not put bearer credentials in image URLs. Validate each format before settlement. The SVG pilot accepts a bounded path-based profile up to 512 KiB and rejects scripts, external references and embedded raster images.

## Pilot decisions

The default PNG catalogue offers GPT Image 2 via OpenRouter at low quality and a fixed square size. The separate SVG catalogue offers Recraft V4 via Cheaper Inference. The
operator explicitly sets the price. An authenticated image catalogue keeps
the offer separate from chat model discovery. The session must hold Clear
Brazil Inference Credits. A versioned offer and a required idempotency key
bind the purchase to the reviewed settings and prompt.

Clear402 stores the encrypted PNG or SVG alongside the payment intent before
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

The image pilot accepts only Clear Brazil Inference Credits. Each offer specifies
its own pricing mode. At the GPT Image 2 rate of 25 credits per output
token, 196 output tokens cost 4,900 credits with free input. With a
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
