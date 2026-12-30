# 030 — The Economics of Successful Task Completion

**29–30 December 2026** · [Visitor overview](../website/milestone-030.md) · [All 27 settlements](../website/assets/030-pomodoro-settlements.csv)

Qwen4 35B A3B delivered a working timer in 88 lines. Cheaper Inference billed **$0.001422** for four calls. Clear402 charged the buyer **6,307 Inference Credits**. Qwen3 Coder finished 66 seconds sooner and cost the buyer only 2,360 credits, yet its estimated upstream bill was about three times higher.

That reversal gave us a reason to change the Qwen4 rate. On 30 December we lowered it from 1,000,000 to **250,000 Inference Credits per million output tokens**. Applied to the same four calls, the new rate gives **1,578 credits**. The original settlement stands.

## The assignment

We extended the three-model test from 29 December with Claude Sonnet 4.6 and Qwen4 the following day. We matched the initial user message in five fresh Goose Desktop conversations. Each used the [Clear402 Session API Key interface](029-ecash-backed-ephemeral-api-sessions.md) and could choose its own tools.

> Create a polished Pomodoro productivity timer in a single index.html file. Include a circular countdown progress indicator, a 25-minute work session, a 5-minute break, Start, Pause and Reset buttons, and a completed session counter. Include a 10-second demonstration mode so I can test it immediately. Use a minimalist dark theme with elegant typography and smooth animations. Everything must work offline without external dependencies. Keep the implementation under 150 lines. Save the file directly and confirm when finished.

## What Goose spent

| Model and provider | Calls | Input | Cached subset | Output | Total tokens | Inference Credits | Elapsed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3 Coder 480B via OpenRouter | 3 | 10,964 | 6,224 | 2,360 | 13,324 | 2,360 | 43 s |
| Gemini 3.1 Flash-Lite via Google | 12 | 68,286 | 26,147 | 2,194 | 70,480 | 2,194 | 3 min 00 s |
| Qwen3 8B via Ollama on Boumster | 4 | 8,103 | 0 | 2,210 | 10,313 | 1,107 | 4 min 31 s |
| Claude Sonnet 4.6 via OpenRouter | 4 | 19,722 | 0 | 2,324 | 22,046 | 9,404 | 1 min 13 s |
| Qwen4 35B A3B via Cheaper Inference | 4 | 18,941 | 0 | 6,307 | 25,248 | 6,307 | 1 min 49 s |
| **Total** | **27** | **126,016** | **32,371** | **15,395** | **141,411** | **21,372** | |

We matched Goose timestamps to metered receipts and completed purchases on Beelink. All 27 calls settled, including background requests. Input includes cached tokens. Elapsed time runs from the initial user message to the final assistant reply, including tools and approval waits. We counted the successful Claude conversation separately from an earlier rejected attempt.

Qwen3 Coder, Gemini and Qwen4 each billed one credit per output token with free input. Boumster charged half that rate, rounded up on every call. Its four outputs of 7, 115, 2,031 and 57 tokens cost 4 + 58 + 1,016 + 29 = 1,107 credits. Claude charged 300,000 per million uncached input tokens, 30,000 per million cached reads and 1,500,000 per million output tokens.

## What worked in the browser

We opened the final files without edits in isolated offline Chrome pages at 760 × 610. We ran the demos in real time, advanced the browser clock through full cycles and checked the controls. A usable cycle required a visible countdown, working controls, a return to work after the break and one counter increment per work period.

| Model | Work, break and counter | Controls, display and demo | Final file |
| --- | --- | --- | --- |
| Qwen4 35B A3B | Correct at 25 and 30 minutes | Smooth ring, combined Start/Pause, ten-second demo from rest | index.html, 88 lines |
| Claude Sonnet 4.6 | Counted once, switched one second late at each boundary | Clear controls and separate break counter, eleven-second demo | index.html, 88 lines |
| Qwen3 Coder | Correct cycle and counter | Controls and demo worked, digits shifted during pulse | index.html, 298 lines |
| Gemini Flash-Lite | Work finished late, no break in final file | Ring blocked Pause and Reset, eleven-second demo | zen-pomodoro.html, 48 lines |
| Qwen3 8B | Forced demo, negative time and false increments | Overlapping intervals, obscured digits, hit zero after five seconds | pomodoro-timer.html, 251 lines |

**Qwen4 was the only final file to pass the core timing, control, filename and length checks together.** Selecting Demo during active work changed the label immediately but kept the original countdown. Claude used distinct buttons and a more readable display, but its timer waited an extra tick at zero. Gemini produced an earlier version with break logic and blocked controls. Both versions contributed to its cost. The [visitor overview](../website/milestone-030.md) includes all five screenshots.

### Quality and buyer value

Our subjective review weighted functionality at 60%, visual design at 20%, implementation constraints at 10% and reliability at 10%. These scores describe individual submissions. They cannot predict the chance of success on the next task.

| Model | Review score / 100 | Points per 1,000 credits at the price paid |
| --- | ---: | ---: |
| Qwen4 35B A3B | 96 | 15.2 |
| Claude Sonnet 4.6 | 93 | 9.9 |
| Qwen3 Coder | 90 | 38.1 |
| Gemini Flash-Lite | 60 | 27.3 |
| Qwen3 8B | 20 | 18.1 |

Qwen3 Coder gave the most points per credit at the original rates if the buyer could relax the line limit. If the line limit mattered, its cost to satisfy the entire brief remained unknown. Gemini saved 166 credits over Qwen3 Coder, leaving less than 166 credits for a successful repair to stay cheaper. We bought no repairs.

## What the provider paid

| Model | Upstream USD | Evidence | USD per million credits charged |
| --- | ---: | --- | ---: |
| Qwen4 35B A3B | $0.001422 | Four matched Cheaper Inference billing records | $0.23 |
| Qwen3 Coder | ~$0.004404 | Estimated from [024](../website/milestone-024.md) | ~$1.87 |
| Claude Sonnet 4.6 | ~$0.094026 | Estimated from [033](../website/milestone-033.md) | ~$10.00 |
| Gemini Flash-Lite | $0 | Google free tier used in this trial | $0 at this tier |
| Qwen3 8B | Unmeasured | Self-hosted hardware, electricity and operations | Unknown |

For Qwen3 Coder we applied $0.30 per million uncached input tokens, $0.10 per million cached reads and $1.00 per million output tokens. Claude used $3.00, $0.30 and $15.00 respectively. Only Qwen4 has an invoice-level match for each request here. Its bill was about one sixty-sixth of Claude’s estimate despite producing more than twice as many output tokens.

## Repricing Qwen4

The [Cheaper Inference request history](https://www.cheaperinference.com/docs) matched all four input and output counts. Each row below shows one settled request. Clear402 rounds the weighted charge up to a whole credit once per call.

| Call | Input | Output | Billed USD | Paid credits | At 250,000 per million |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 531 | 52 | $0.000021 | 52 | 13 |
| 2 | 4,991 | 5,447 | $0.000944 | 5,447 | 1,362 |
| 3 | 6,654 | 490 | $0.000240 | 490 | 123 |
| 4 | 6,765 | 318 | $0.000217 | 318 | 80 |
| **Total** | **18,941** | **6,307** | **$0.001422** | **6,307** | **1,578** |

At the new price, each call costs `ceil(output tokens / 4)`. Rounding the combined total would give 1,577 and understate the bill by one credit. The CSV retains the original charges. Its final column is a calculation for Qwen4 only. Blank billing cells mean no matched dollar record.

| Output credits per million tokens | Cost of the same four calls | Status |
| ---: | ---: | --- |
| 1,000,000 | 6,307 | Original charge |
| 500,000 | 3,154 | Scenario |
| 250,000 | 1,578 | New rate verified by an unpaid quote |
| 100,000 | 632 | Scenario |

## What changes for a provider and an agent

A provider can negotiate upstream prices, set model-specific credit rates and choose a selling price for credits. Each decision has a different effect. With Qwen4 at the new rate, the same output would cost the buyer **782 fewer credits than Qwen3 Coder**. The provider would need about **$0.90 per million credits** just to cover this Qwen4 bill, up from $0.23 at the original rate. Neither figure measures profit. Input was free to the buyer and still cost the provider money.

An agent can use the same credit identity across compatible models and compare the cost of getting usable work. A model that needs another attempt may exhaust the apparent saving. Clear402 publishes the rates and settles calls. The harness or buyer decides what counts as finished.

One run per model cannot establish a general ranking. Repeat the experiment in clean workspaces with acceptance tests fixed in advance and the same repair budget. Track time, intervention, retries and abandoned attempts. Divide all spending by accepted results and report zero successes when none qualify. Include [upstream charges on failed calls](../website/milestone-033.md) when evaluating whether a rate is sustainable.
