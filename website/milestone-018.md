# 018 — Funded Software Development

**Goose started with 10 Inference Credits, built a playable game and had 7 left.**

In [An Allowance for AI](milestone-017.md), we imagined giving a young
developer prepaid access to a coding assistant. We tried it on a Mac with
a working version of Goose connected to Clear402.

## Build me a game

The assignment was simple. Create Memory Match in a single file that
opens in a browser. Give it sixteen colourful cards, eight matching pairs,
a move counter, a timer and a restart button.

The developer loaded a ten-credit token from OakGate, entered the assignment
and approved the local file operations. Goose wrote the game. The developer
opened `index.html` and played it. No dependencies to install, and no
personal AI subscription or provider API key required.

## Where the three credits went

Goose used Mistral Small through OpenRouter at **one Clear Brazil Inference
Credit per answer**. One assignment took three answers.

[![Goose started with 10 Inference Credits. Clear402 returned 9 after the file request, 8 after the game code and 7 after the explanation.](assets/goose-memory-match.svg)](assets/goose-memory-match.svg)

[Open the full-size Memory Match diagram](assets/goose-memory-match.svg)

For the first answer, Goose handed Clear402 the ten-credit token and
received nine credits in change. It used that change to buy the next
answer. Clear402 recorded three purchases and Goose showed seven credits
ready for another assignment.

The developer can play the game as often as they like for free. Asking
Goose to add a new level would use more credits. The number of answers
needed determines the cost at this rate.

## What happens if a request fails?

Two earlier attempts ended in gateway errors. Goose held the credits
in reserve while the payment was uncertain. Each time, Clear402 verified
that no payment had settled and the credits were still unspent. All ten
were available again before the successful build.

!!! note "What you can try today"
    The live test used the [Goose command-line fork](https://github.com/trbouma/goose/blob/3831142a494d59cdb111abdf1d3daf5e89344d4e/CLEAR402.md).
    The loaded token limited total spending. A separate budget for each
    assignment, QR top-ups inside Goose and a desktop interface for the
    provider are future work.

[Read the live test report](https://github.com/trbouma/clear402/blob/main/docs/018-funded-software-development.md){ .md-button .md-button--primary }
[Explore the coding API](api-reference/chat-completions.md#coding-conversations){ .md-button }
