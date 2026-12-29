# 030 — The Economics of Successful Task Completion

**29 December 2026** · [Visitor overview](../website/milestone-030.md) · [Settlement data](../website/assets/030-pomodoro-settlements.csv)

The lowest-priced model spent 1,107 Inference Credits and produced a timer that counted below zero. Qwen3 Coder spent 2,360 credits and delivered the only working Pomodoro cycle on the first attempt. All 19 purchases settled. Only one of the three final applications was usable without repair.

[Milestone 029](029-ecash-backed-ephemeral-api-sessions.md) established that a client can change models on one prepaid balance. Here we ask how an agent should choose among those offers when the buyer cares about a working result.

## The assignment

We used unmodified Goose Desktop with one Clear402 Session API Key and three fresh conversations. We verified that the initial instructions were identical. Each run had access to tools and chose its own steps.

> Create a polished Pomodoro productivity timer in a single index.html file. Include a circular countdown progress indicator, a 25-minute work session, a 5-minute break, Start, Pause and Reset buttons, and a completed session counter. Include a 10-second demonstration mode so I can test it immediately. Use a minimalist dark theme with elegant typography and smooth animations. Everything must work offline without external dependencies. Keep the implementation under 150 lines. Save the file directly and confirm when finished.

## What the session paid

We matched Goose conversations to saved session answers and completed metered receipts on Beelink. Counts include background requests. Input includes the cached subset. Elapsed time runs from the first user message to the final assistant response, including tool execution and any approval delays.

| Model and provider | Calls | Input | Cached subset | Output | Total tokens | Credits | Elapsed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3 Coder 480B via OpenRouter | 3 | 10,964 | 6,224 | 2,360 | 13,324 | 2,360 | 43 s |
| Gemini 3.1 Flash-Lite via Google | 12 | 68,286 | 26,147 | 2,194 | 70,480 | 2,194 | 3 min 00 s |
| Qwen3 8B via Ollama on Boumster | 4 | 8,103 | 0 | 2,210 | 10,313 | 1,107 | 4 min 31 s |
| **Total** | **19** | **87,353** | **32,371** | **6,764** | **94,117** | **5,661** | |

All three offers priced both kinds of input at zero. OpenRouter and Google routes charged one credit per output token. Boumster charged 500,000 credits per million output tokens, rounding up on each call. Its four outputs of 7, 115, 2,031 and 57 tokens cost 4 + 58 + 1,016 + 29 = **1,107 credits**. Rounding only the aggregate would understate the charge by two credits.

The opening balance of 87,769 fell to 85,409, then 83,215, then **82,108 available with zero reserved**. These amounts describe what the buyer paid. They do not measure upstream provider costs or margins.

## What worked in the browser

We opened the generated HTML in isolated, offline Chrome pages at 760 × 610. We ran demos in real time, advanced the browser clock for work and break transitions, inspected console errors and checked which element received a click at each button’s centre. We did not edit the files. The usability test required a visible countdown, usable controls, a work-to-break-to-work cycle and a counter that increments once per work period.

| Check | Qwen3 Coder | Gemini Flash-Lite | Qwen3 8B |
| --- | --- | --- | --- |
| Single offline file | Yes | Yes | Yes |
| 25-minute work period | Passed | One second late | Forced into demo |
| Five-minute break | Returned to work | Missing | No usable break |
| Start, pause, resume and reset | Passed | Ring blocked Pause and Reset clicks | Overlapping timers |
| Completed sessions | Correct | Incremented after work | Repeated false increments |
| Ten-second demo | Passed | Finished after 11 seconds | Hit zero after about 5 seconds |
| Circular progress and appearance | Ring worked, digits shifted during pulse | Ring overlapped controls | Graphic obscured digits |
| Requested filename and fewer than 150 lines | index.html, 298 lines | zen-pomodoro.html, 48 lines | pomodoro-timer.html, 251 lines |

**No submission satisfied every instruction.** Qwen3 Coder passed the functional test but exceeded the line limit. Gemini also generated an earlier Goose app with break logic. Its graphic intercepted clicks on all three buttons. We evaluated the standalone file named in Gemini’s final message and included the cost of both attempts in its run. Qwen3 8B attempted to reassign a constant during initialization and started two intervals on Start.

## How much was a working result worth?

Gemini saved 166 credits compared with Qwen3 Coder. Its repairs would have to cost **less than 166 credits** to finish cheaper. Boumster had 1,253 credits of headroom. We did not purchase repairs, so their cost and success remain unknown.

The review also assigned subjective scores using functionality (60%), visual design (20%), implementation constraints (10%) and reliability (10%). These judgements supplement the functional test. They are not measured success probabilities.

| Model | Review score out of 100 | Points per 1,000 credits |
| --- | ---: | ---: |
| Qwen3 Coder | 90 | 38.1 |
| Gemini Flash-Lite | 60 | 27.3 |
| Qwen3 8B | 20 | 18.1 |

## What to measure next

One run per model cannot establish a general ranking. Provider, hardware, tool choices and approval times varied. A different input rate would also change the comparison, especially for Gemini’s 68,286 input tokens.

For a repeatable benchmark, specify acceptance tests before generation, repeat each assignment in clean workspaces, and allow the same repair budget. Track elapsed time and human intervention separately. For each strategy, divide all credits spent, including retries, repairs and abandoned runs, by the number of accepted results. If none pass, report zero successes and the spend. A failed first attempt has no observed cost to completion yet.

Clear402 can publish prices and settle purchases. The harness or buyer decides what counts as finished and whether a repair is worth buying.
