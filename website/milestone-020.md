# 020 — Economic Awareness in Funded Agent Harnesses

**Give the agent a token. Let it do its work. Give it back the change.**

Our goal is to make Clear402 as easy to use as an API key, with
**immediate economic feedback**. A coding assistant can keep writing
code and running tests as usual. After each settled payment, its app
can show what the answer cost and how much came back.

> **1 Inference Credit spent · 1,571 returned in change**

## A Bitcoin savings calculator for one credit

We asked Goose to build a calculator that runs in a browser. Enter
1,000 satoshis a day for five years and it shows **1,825,000 sats**
or **0.01825000 BTC**, using 365 days per year.

Goose ran in **standard mode**. In one call, Mistral Small 3.2 24B
through OpenRouter generated the HTML, CSS and JavaScript. Clear402
charged one Inference Credit and Goose saved the change.

| Starting allowance | Cost of the answer | Available for the next task |
| ---: | ---: | ---: |
| 1,572 credits | 1 credit | 1,571 credits |

We saved the page, refined its layout and input checks, and tested it
in Chrome at phone and desktop widths. Those steps happened locally.

**Economic awareness is optional.** Goose could use the change from
a previous assignment without changing how it approached the calculator.
The next example shows where adapting the plan to the budget helped.
It also explains where those 1,572 credits came from.

## What happened on the next eight calls?

We asked Goose to turn the calculator into a dashboard. Its Clear402
provider held a Cashu token in place of a provider API key. Anyone holding
that token could spend it. After each paid answer the provider saved the
change securely and used it to pay for the next one. Goose kept its
usual workflow for inspecting and editing files.

**1,571 credits in · 8 calls at 1 credit each · 1,563 credits left**

The payments worked. The dashboard still needed repairs because its
JavaScript ended mid-function. A receipt tells us what the agent spent.
A browser test tells us whether the work is finished.

With [metered pricing](milestone-019.md), each answer can cost a
different number of credits. The agent can still pay with a token and
continue with the change.

## Could 1,791 credits finish the game?

Goose had already added three stars to the Memory Match victory screen.
It had even written the animation. One piece was missing. The game
still needed to decide how many stars the player had earned.

Goose had **1,791 Inference Credits left**. Its next request included so
much earlier work that it stopped before sending payment. We gave DeepSeek
a fresh request with just the scoring rules and the names of the elements
already on screen. **The missing function cost 219 credits.**

| What happened | Credits spent | Credits left |
| --- | ---: | ---: |
| Start the assignment | 0 | 5,313 |
| Inspect the game and add the stars and animation | 3,522 | 1,791 |
| Stop before sending the oversized request | 0 | 1,791 |
| Buy the remaining JavaScript in a fresh conversation | 219 | 1,572 |

We connected the function to the game and ran ten simulated games.
The whole assignment used **3,741 credits**. The last 219 bought one
specific piece of work.

## Is a shorter conversation always cheaper?

A coding assistant often sends the same project instructions with each
question. **Prompt caching** lets the provider reuse work it has already
done on the opening part of a request.

In eight DeepSeek calls through Numes, the provider reported **77.2% of the input as cached**. In one call, it reused 3,542 of 4,074 input tokens.
The remaining 532 were uncached. Clear402's experimental rate still counted
all 4,074 when pricing the request.

| What we measured | Eight calls |
| --- | ---: |
| Input tokens | 25,788 |
| Input tokens reported as cached | 19,906 |
| Output tokens | 1,569 |
| Provider cost shown by Numes | 9 sats |
| Price calculated at Clear402's 100× rates | 3,209 credits |

The dashboard shows a sample of calls. The **3,741 credits** for the
whole game assignment came from Goose's balance. We can't match every
call to that assignment or tell how much money caching saved from these
figures alone.

For the agent, a short handoff can leave more room in the budget for an answer. For
the provider, keeping familiar instructions in place may save computation.
Cut too much and the agent may have to pay to inspect the same files again.
**The useful measure is what it costs to finish and check the work.**

## What changes when an agent carries its own funds?

An API key usually tells a provider which account to bill. Some providers
show costs immediately, while others invoice later. With Clear402, the
app receives the money left over from the purchase in the response itself.
It can spend that change on the next answer.

That makes an allowance practical. A parent or employer can give an
assistant a prepaid token without sharing the rest of their account.

## What happens behind the scenes

In this **API-first** design, the harness directs the work. Its payment
code handles the quote, checks the receipt and safely replaces the spent
token with any change. That takes more than pasting a token into an API
key field today. Here is how the last game edit worked.

| Step | What happened |
| --- | --- |
| Set a limit | We allowed up to 600 credits for the missing function. |
| Check the price | The app asked for terms without sending money. |
| Pay | The app sent its 1,791-credit token with the approved quote. |
| Get change | The answer cost 219 credits. The app received a new token worth 1,572. |
| Continue | We checked the result in the game. The change was available for another task. |

The limit controls what Clear402 can charge. The gateway still receives
the full token, so give the agent only the funds you intend to put at risk.
The app keeps the token private and out of the AI conversation.

A service can charge a fixed price or meter the work. Either way, the
agent can use the change for its next purchase when the offer supports it.
If the next answer won't fit the budget, the agent can shorten the request,
finish locally or ask for a top-up.

## A shorter handoff

Imagine handing the work to another developer. What would they need
to pick up where you left off?

> The stars and animation are in place. Add the rating logic and clear it
> on restart. Check that 12 moves earns three stars, 13 and 18 earn two,
> and 19 earns one.

That is the idea behind **context renewal**. The harness keeps the work
on disk and sends a shorter account of what matters next. It can prepare
that note locally without buying another AI answer.

!!! note "When to pause"
    If a request is too large and no payment was sent, the harness can
    try a smaller request. If payment was sent and the result is uncertain,
    recover that purchase first. Starting over could pay twice.

## What works today?

We made the short handoff manually in the live game experiment.
Our Goose fork can prepare handoffs automatically when a user opts
into credit-aware mode for metered DeepSeek coding sessions. We tested that behavior with simulated funds. A live trial
will show how reliably the model continues on its own.

The [chat API](api-reference/chat-completions.md) already quotes a
metered request before payment and limits the answer to fit the budget.
We propose adding guidance on how much context to remove when a request
is too large.

Developers can integrate directly over HTTPS. The optional Python SDK
helps with fixed-price purchases, change and recovery. A proposed local
OpenAI-compatible proxy could help existing apps use the same API without
handling the payment token themselves.

[Explore the live pricing experiments](milestone-019.md) · [Meet the Python SDK](milestone-007.md)

[Read the architecture brief](https://github.com/trbouma/clear402/blob/main/docs/020-economic-awareness-in-funded-agent-harnesses.md){ .md-button .md-button--primary }
