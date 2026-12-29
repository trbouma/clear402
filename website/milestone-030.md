---
title: The Economics of Successful Task Completion
description: Three AI models built the same Pomodoro timer in Goose Desktop. Compare what each cost, how long it took and what happened when we pressed Start.
---

# 030 — The Economics of Successful Task Completion

**Would you pay 166 extra credits for a timer that knows when to take a break?**

We asked three AI models to build the same Pomodoro timer. A Pomodoro timer
counts down 25 minutes of focused work, then gives you a five-minute break.
We wanted a ring that showed time remaining, a session counter and a
ten-second demo so we could try it immediately.

We started three fresh conversations in Goose Desktop, pasted the same
prompt and switched models using [one prepaid Session API Key](milestone-029.md).
All three models said they were done. Then we pressed Start.

## What we got for our credits

| Model | Inference Credits | Elapsed time | What happened |
| --- | ---: | ---: | --- |
| Qwen3 Coder 480B | 2,360 | 43 sec | Completed a full work and break cycle |
| Gemini 3.1 Flash-Lite | 2,194 | 3 min | Counted down, then skipped the break |
| Qwen3 8B | 1,107 | 4 min 31 sec | Counted past zero |

**Qwen3 Coder delivered the best value in this trial.** It was the fastest
and the only one we could use for a full Pomodoro cycle without repairs.
It still missed a requirement. We asked for fewer than 150 lines of code
and got 298.

## See the three timers

Choose a tab to see each application as it opened in the same offline browser.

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

## Why the prices were so close for two models

Gemini processed more than five times as many tokens as Qwen3 Coder.
But each offer charged only for the text and tool instructions the
model produced. Reading input was free to the buyer in this test.

| Model | Calls | Input tokens | Output tokens | Credits per output token |
| --- | ---: | ---: | ---: | ---: |
| Qwen3 Coder | 3 | 10,964 | 2,360 | 1 |
| Gemini Flash-Lite | 12 | 68,286 | 2,194 | 1 |
| Qwen3 8B | 4 | 8,103 | 2,210 | 0.5 |

Clear402 rounded each call up to a whole credit. All 19 calls settled,
using **5,661 of 87,769 credits**. The same key had 82,108 left to spend.

## When is a repair worth buying?

Gemini saved 166 credits on the first attempt. A successful fix costing
100 credits would bring its total to 2,294, still cheaper than Qwen3 Coder.
A 200-credit fix would put it over. We did not buy either repair.

That is the decision an agent with a limited allowance faces. Before
choosing a cheaper model, it helps to know how often the first answer
works and how much a second attempt usually costs.

We tried each model once. We timed the whole Goose conversation,
including tools and approval waits. We ran the demos in real time and
advanced the browser clock to check the longer cycles. Other tasks,
prices and tool choices could produce a different winner.

[Download all 19 settlements (CSV)](assets/030-pomodoro-settlements.csv){ .md-button }
[Read the prompt and test results](https://github.com/trbouma/clear402/blob/main/docs/030-the-economics-of-successful-task-completion.md){ .md-button }
