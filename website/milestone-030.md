---
title: The Economics of Successful Task Completion
description: Five models built the same Pomodoro timer in Goose Desktop. Compare the working apps, the credits spent and why Clear402 lowered the Qwen4 rate.
---

# 030 — The Economics of Successful Task Completion

**Which timer would you buy?** One was ready in 43 seconds. Another
met the timing and file requirements in just 88 lines. The cheapest
one counted past zero.

We gave five models the same assignment in separate Goose Desktop chats.
Build a timer for 25 minutes of work followed by a five-minute break.
Include a progress ring, controls, a session counter and a ten-second
demo. Save it as one offline file called `index.html` in fewer than 150 lines.

Goose used [prepaid Session API Keys](milestone-029.md) to pay for the work.
All 27 calls settled. Then we pressed Start.

## What the buyer got

| Model | Credits paid | Time | Result |
| --- | ---: | ---: | --- |
| Qwen4 35B A3B | 6,307 | 1 min 49 s | Correct cycle and demo in 88 lines |
| Claude Sonnet 4.6 | 9,404 | 1 min 13 s | Clear controls, one second late at each transition |
| Qwen3 Coder 480B | 2,360 | 43 s | Fastest working cycle, 298 lines |
| Gemini 3.1 Flash-Lite | 2,194 | 3 min | Skipped the break |
| Qwen3 8B | 1,107 | 4 min 31 s | Counted past zero |

**Qwen4 was the best fit for the full brief.** If the line limit was flexible,
Qwen3 Coder delivered a working cycle faster and for fewer credits at the
original prices. Across the five runs we spent **21,372 Inference Credits**.

## See the five timers

Choose a tab to compare the files in the same offline browser.

=== "Qwen4 35B A3B"

    ![Qwen4 timer with a coral ring, Start, Reset and Demo controls and a session counter](assets/030-qwen4.png)

    **Cheaper Inference.** Start became Pause while running. The timer
    counted one session, switched to a five-minute break and returned
    to work on time. The ten-second demo worked when selected before
    starting. Switching to Demo mid-session changed the label but kept
    the long countdown.

=== "Claude Sonnet 4.6"

    ![Claude timer with a purple ring, separate Start, Pause and Reset buttons and work and break counters](assets/030-claude.png)

    **OpenRouter.** Easy-to-read digits and separate counters made the
    timer simple to follow. It waited an extra second at zero before
    switching phases. The ten-second demo took eleven seconds.

=== "Qwen3 Coder"

    ![Dark blue timer with a coral ring, a 25-minute display and three separate controls](assets/030-qwen-coder.png)

    **OpenRouter.** Start, Pause and Reset worked. After 25 minutes the
    timer counted one completed session, started a five-minute break and
    then returned to work. The digits shifted off centre during the final
    seconds of the demo.

=== "Gemini Flash-Lite"

    ![The circular timer overlaps the Pause and Reset buttons in Gemini’s standalone page](assets/030-gemini.png)

    **Google.** The ring intercepted clicks in the middle of Pause and
    Reset. The ten-second demo took eleven seconds. The final file had
    no break timer. An earlier version inside Goose included a break,
    but the ring blocked its controls too.

=== "Qwen3 8B"

    ![A purple and white graphic hides the countdown on the locally generated timer](assets/030-qwen-local.png)

    **Boumster, our own server.** The graphic covered the time.
    Pressing Start ran two countdowns at once. The ten-second demo hit
    zero in about five seconds and kept adding completed sessions.

## Why we lowered the Qwen4 price

The buyer pays in credits. The provider pays for the model calls.
Those two costs can move in different directions.

| Model | Calls | Input tokens | Output tokens | Upstream cost (USD) |
| --- | ---: | ---: | ---: | ---: |
| Qwen4 | 4 | 18,941 | 6,307 | $0.001422 billed |
| Claude | 4 | 19,722 | 2,324 | ~$0.094026 estimated |
| Qwen3 Coder | 3 | 10,964 | 2,360 | ~$0.004404 estimated |
| Gemini | 12 | 68,286 | 2,194 | $0 on the free tier |
| Qwen3 8B | 4 | 8,103 | 2,210 | Local running costs unmeasured |

We matched Qwen4’s four calls to Cheaper Inference’s billing records.
Its bill was about a third of Qwen3 Coder’s estimated cost. Yet the buyer
spent more than twice as many credits on Qwen4. Both models charged one
credit per output token, and Qwen4 produced much more output.

On 30 December 2026 we changed **Qwen4 alone** to **250,000 credits per
million output tokens**. Input and cached input remain free to the buyer.
Each call now costs one credit for every four output tokens or part thereof.

| | Call 1 | Call 2 | Call 3 | Call 4 | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Credits actually paid | 52 | 5,447 | 490 | 318 | **6,307** |
| Same usage at the new rate | 13 | 1,362 | 123 | 80 | **1,578** |

We verified the new rate with an unpaid quote. The second row shows
what the original calls would cost today. We did not rerun the assignment
or change the original charges.

## What can a credit buy?

At the new rate, the same Qwen4 result would cost **782 fewer credits**
than the Qwen3 Coder run. A provider can pass some of its savings on to
buyers by adjusting one model’s rate. An agent can spend the same kind
of credit on whichever compatible model best fits the task.

The price of a first attempt is only part of that decision. Gemini saved
166 credits over Qwen3 Coder. A repair costing 200 credits would erase
that saving. We did not buy repairs.

We tried each model once. Times include tools and approval waits. We
timed the demos in real time and advanced the browser clock for full
cycles. Different tasks and retries can change both the winner and the
[provider’s costs](milestone-033.md).

[Download all 27 settlements (CSV)](assets/030-pomodoro-settlements.csv){ .md-button }
[Read the prompt and test results](https://github.com/trbouma/clear402/blob/main/docs/030-the-economics-of-successful-task-completion.md){ .md-button }
