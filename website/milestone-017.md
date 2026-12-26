# 017 — An Allowance for AI

**A family use case for Prepaid Intelligence**

Your nephew wants to make video games. You've set up a Mac mini for him,
and he'd love a little help with the code. Do you want to sign up for
another monthly subscription before he's even made his first game?

Imagine giving him **100 Inference Credits** for the weekend. His coding
assistant shows a QR code on the Mac. You scan it with OakGate, check the
amount and tap approve. You keep your wallet and account details to
yourself. He gets to decide when to ask for help.

## His first game

> “I want to land a spaceship on the Moon. If I come in too fast, it
> should crash.”

The assistant suggests a speed limit and writes the landing code. He
tries it. Even the gentlest landing ends in an explosion.

He could spend another credit asking for help. Instead, he adds a speed
display and discovers the ship is still accelerating after touchdown.
Now he knows exactly what to ask.

> “How do I turn off gravity when the ship touches the ground?”

At an example price of one credit per AI call, here's his Saturday morning.

| Activity | Cost | Left |
| --- | ---: | ---: |
| Start with the allowance | — | 100 |
| Ask how to judge a safe landing | 1 | 99 |
| Get help writing the code | 1 | 98 |
| Test ten landings and add a speed display himself | 0 | 98 |
| Ask how to fix the crash | 1 | **97** |

He can play all afternoon for free. The remaining 97 credits are there
for his next idea.

## Where does the change go?

On the first call, the assistant sends a digital token worth 100 credits
to Clear402. It gets an answer and a new token worth 99 credits in change.
It saves that token for next time. This is how a compatible assistant can
pay as it goes without storing your provider API key.

One instruction can take several AI calls. He could give the assistant a
five-credit limit for the landing feature. If it finishes in three calls
at this price, he keeps the other two credits in his balance.

## When the allowance runs out

The assistant pauses paid work. There's no automatic refill or charge to
your card. You can scan a new QR code if you want to give him more.
He can still edit and play his game.

!!! note "What a family would still decide"
    An allowance limits spending. Families still need to choose an
    age-appropriate service and decide what the assistant can read, run
    and send off the Mac.

## Could I try this today?

[Taskwell](https://taskwell.safebox.dev/) already demonstrates the payment
side with funded writing assignments. The coding assistant in this story
is a proposed use case. A developer would need to connect a coding tool
to Clear402 and offer a model that accepts these credits.

[See how Goose built Memory Match for three credits](milestone-018.md)

[See how a top-up works](milestone-016.md){ .md-button .md-button--primary }
[Read the full use case](https://github.com/trbouma/clear402/blob/main/docs/017-an-allowance-for-ai.md){ .md-button }
