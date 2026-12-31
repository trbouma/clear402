---
title: "Prepaid Intelligence: What We’ve Accomplished and What We’ve Learned"
description: How a device bought news, an assistant built a calculator and a coding agent paid our own GPU to help create a timer.
---

# 028 — Prepaid Intelligence: What We’ve Accomplished and What We’ve Learned

**How does an AI answer become a file on your computer?**

We asked Goose, a coding assistant, to build a five-minute countdown
timer. We wanted cyan digits, a dark background and three buttons.
Goose had 563 Inference Credits left to spend.

A moment later, Goose asked permission to save a file. That small
interruption explains a lot about how AI agents work.

## The model asked. Goose acted.

A chat model can write the code for a timer in a reply. To save it on
your computer, something needs permission to write a file.

Goose told the model which tools were available. The model sent back a
**tool call**, a request that named the tool and supplied the filename
and the code. We approved it. Goose wrote `timer.html` on the Mac and
reported the result to the model. The model confirmed the work.

An application that organizes those steps is called an **agent harness**.
It decides which tools to offer, when to ask you and what to send back
to the model.

That distinction changed how we chose models. In our tests, two smaller
Qwen coding models could write code but described tool calls in ordinary
text. They worked for chat. Qwen3 8B returned a request Goose could act
on and understood the result.

## Who got paid?

We ran Qwen3 8B on a computer called Boumster, using Ollama to run
the model on its graphics card. On a second computer, Beelink, Clear402
published the price, accepted payment and returned change. We could
sell answers from our own hardware without going through an AI broker.

In this experiment, the modified Goose client paid with a [Credit Key](milestone-025.md). Think of it as
digital cash that an AI service agrees to accept. You can give an agent
a limited allowance and keep your provider account credentials private.
Protect the key as you would cash. Someone who copies it could spend it.

| What Goose bought | Credits spent | Credits left |
| --- | ---: | ---: |
| Code and a request to save it | 153 | 410 |
| Confirmation after the file was saved | 31 | 379 |

**Two answers cost 184 credits.** The first purchase returned a new
Credit Key worth 410 credits. Goose used it for the second purchase
and kept the remaining 379 for another job.

Later, [unmodified Goose used a Prepaid Key](milestone-029.md).
The [three-key guide](concepts.md) explains how the funder could keep
withdrawal authority while Goose spent the allowance.

## Why did the second answer need a smaller limit?

A model has a limited amount of working space, called its **context
window**. The instructions, earlier code, tool results and next answer
all need to fit. Even when reading is free, the words take up space.

Goose could afford 820 more tokens, the small pieces of text a model
reads and writes. The gateway estimated there was room for 609.
Goose lowered its request automatically. The confirmation took just
61 tokens. We paid one credit for every two tokens written, rounded
up for each answer.

## Three ways to use an allowance

- **A device buys a service.** On [SmartThing](https://smartthing.safebox.dev/milestone-004/),
  pressing *Brief Now* bought a world briefing for one credit.
- **A person assigns a task.** In [Taskwell](https://trbouma.github.io/taskwell/milestone-005/),
  someone described a Bitcoin savings calculator and received a web
  application they could preview. That offer charged for reading and writing.
- **An agent works on your computer.** [Goose](milestone-027.md) could
  spend its allowance on answers. We still controlled permission to
  change our files.

A provider can charge a fixed amount for a briefing or price the work
a model does on each call. It can even discount repeated material
the model can reuse. The price of an answer and the cost of finishing
a job can be quite different.

## What does a receipt prove?

Our records agreed down to the last credit. Then we inspected the
timer. It kept counting below zero.

That leaves two useful questions for anyone giving an agent an allowance.
**What did the work cost?** Check the receipts. **Did it do what you
wanted?** Try the result.

[Follow the timer experiment](milestone-027.md){ .md-button .md-button--primary }
[Read the technical retrospective](https://github.com/trbouma/clear402/blob/main/docs/028-prepaid-intelligence-what-weve-accomplished-and-what-weve-learned.md){ .md-button }

[How providers set prices](milestone-021.md) · [What the calls cost us](milestone-024.md) · [How Goose found compatible models](milestone-026.md)
