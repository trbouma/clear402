# 020 — Economic Awareness in Funded Agent Harnesses

**Build the payment logic once. Let each agent decide how to use its allowance.**

Our proposed SDK-first approach gives developers a reusable way to pay
for AI. An optional local proxy could bring the same capability to
existing apps that already speak the OpenAI API.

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

With a typical API key, a provider knows which account to bill.
The application can still set limits and watch costs. The provider
usually keeps the account balance.

A funded agent can instead arrive with a prepaid token. A parent,
employer or customer can give it a finite allowance without sharing
access to the rest of their account. After a purchase, the application
must keep the change safe so it can pay for the next step.

That raises two different questions. **What can I afford? What should
I do next?**

## The SDK checks the budget. The harness directs the work.

A **software development kit (SDK)** gives developers reusable code for
handling payments. An **agent harness** is the application that manages
an assignment, chooses tools and checks the result.

| The SDK should answer | The harness should decide |
| --- | --- |
| How many credits are available? | How much should I save for testing? |
| How much room is there for an answer at this price? | Can I ask a smaller question or leave out a tool? |
| Did the payment settle and was the change returned? | Does the answer solve the problem? |
| Can I recover the original purchase? | Did the edit already happen on this computer? |

In the game example, the payment code could calculate whether the next
request fit. Only the harness had the information needed to recognize
that the stars were already on screen.

## Two ways to connect

### Building an agent? Start with the SDK

Imagine adding prepaid AI to a coding assistant. Give it an allowance
once. For each step, the assistant asks the SDK whether the request fits
and how much room is left for an answer. If the price fits the approved
budget, the SDK pays, checks the receipt and saves the change.

If a request is too large, the assistant can ask a smaller question.
If the credits run out, it can ask for a top-up. If a payment is still
pending, it can pause while the SDK recovers the original purchase.

### Already using an app? A local proxy could help

Some apps let you change where they send an AI request. A **local proxy**
is a small program on your computer that could accept a familiar
OpenAI-compatible request and use the same SDK to pay Clear402. The app
would get its answer without handling the prepaid token.

The proxy would need to control which apps can spend the allowance and
recognize retries so a lost reply doesn't lead to a second purchase.
Compatibility depends on how each app sends and retries requests.
The app still decides which files to read and whether to run a tool.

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
Our Goose fork now prepares handoffs automatically in metered coding
sessions. We tested that behavior with simulated funds. A live trial
will show how reliably the model continues on its own.

The existing Python SDK handles fixed-price purchases, change and recovery.
Our next proposed step is to bring metered coding payments and budget
checks into the SDK. The local proxy is a possible follow-up for compatible
apps. Both are proposals for future development.

[Explore the live pricing experiments](milestone-019.md) · [Meet the Python SDK](milestone-007.md)

[Read the architecture brief](https://github.com/trbouma/clear402/blob/main/docs/020-economic-awareness-in-funded-agent-harnesses.md){ .md-button .md-button--primary }
