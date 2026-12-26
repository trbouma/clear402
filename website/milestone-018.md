# 018 — Funded Software Development

**Could you give a coding assistant three credits to fix one bug?**

Your nephew has built a moon lander on his Mac mini. He's down to ten
credits from [his AI allowance](milestone-017.md). The spaceship finally
lands safely, but there's a new problem. Every second it sits on the
Moon, the score goes up by another 60 points.

He wants help fixing it. He also wants to save seven credits for the
next level.

## Give the bug a budget

Imagine opening [Goose Desktop](https://github.com/aaif-goose/goose),
choosing a model that costs one credit per call and setting a limit of
three credits. He gives it one assignment.

> Give me one point when I land. If I take off and land again, I should
> get another point. Can you test both cases?

Here's how the work could unfold.

| What happens | Credits left |
| --- | ---: |
| He starts with ten credits. | **10** |
| The assistant writes a test that catches the runaway score. | **9** |
| It changes the game to award a point only at touchdown. | **8** |
| It explains why the tests now pass and shows him the change. | **7** |

He can run the tests a hundred times on the Mac without buying another
AI answer. Asking the model to interpret the results costs another call.

## What if the third answer doesn't fix it?

The assistant stops. It shows him the unfinished work and the failing
test. He can try his own fix or decide whether to spend another credit.
**The seven credits left in his balance are still his to allocate.**

The distinction matters because one instruction can trigger several AI
calls. A balance tells him what he has. A task limit tells the assistant
how much it may spend on this particular bug.

## How the credits get there

When he needs more, the proposed app would display a QR code. A family
member could scan it with OakGate and approve a top-up. Clear402 would
handle the payment and return a digital token to the app. On a one-credit
call paid with ten credits, the app would receive the answer and nine
credits in change. It would save that change for the next call.

Adding credits wouldn't raise the limit on a task already in progress.
Permission to spend also wouldn't grant permission to read personal files
or run arbitrary commands. Those choices belong to the person using the Mac.

!!! note "What works today"
    [Taskwell](https://taskwell.safebox.dev/) already uses prepaid credits
    for writing assignments. Our Goose fork can discover models and prices.
    In local tests, Clear402 handled a request to inspect code, accepted
    the tool result and recovered a saved tool call and its change after
    a restart. The next step is a paid session inside Goose. The developer
    still controls which files and commands the assistant can use.

    [Explore the optional coding API](api-reference/chat-completions.md#coding-conversations)

[Read the proposed Goose integration](https://github.com/trbouma/clear402/blob/main/docs/018-funded-software-development.md){ .md-button .md-button--primary }
[Follow a QR top-up](milestone-016.md){ .md-button }
