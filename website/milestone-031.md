---
title: Token Estimation and Context Management
description: See why a short request to build a clock nearly exceeded an AI model’s limits, how providers can count tokens and what the buyer actually pays.
---

# 031 — Token Estimation and Context Management

**How can a short request to build a clock be too long for an AI model?**

When we asked Goose Desktop to build a [Retro Digital Clock](milestone-029.md),
Goose sent more than our instructions. One request included descriptions
of 17 tools the model could use. Clear402 had to work out how much room
that left for an answer.

A model reads and writes small pieces of text called **tokens**. The
**context window** is the space it has for both the conversation and
its reply. On our own server, Boumster, Qwen3 8B had room for 8,192 tokens.

## The request that almost got turned away

The request was 18,183 bytes long. Our original shortcut allowed one
token for every byte. That made the request look more than twice as
large as the model could handle. A single token can actually cover
several bytes.

So we gave Clear402 a copy of Qwen3’s **tokenizer**, the software that
splits text into the pieces this model reads. It can count those pieces
on the gateway without running the AI model there.

| How we divided the space | Tokens |
| --- | ---: |
| Qwen3’s context window | 8,192 |
| Estimated conversation and tools | −4,029 |
| Extra room for differences in formatting | −256 |
| **Room left for the reply** | **3,907** |

The offer at the time allowed replies of up to 2,048 tokens. The full
allowance fit. Goose could continue without discarding the conversation
or removing a tool.

## What did the buyer pay?

The model reported 3,365 input tokens and produced just **110 output
tokens** to ask Goose to use a tool. Input was free on this offer. At
one credit per two output tokens, the call cost **55 Inference Credits**.
The four calls that built the clock cost **721 credits** in total.

The estimate helped Clear402 decide whether to accept the request.
The model’s reported usage, checked against the agreed limits, determined
the charge. Unused space in the context window cost nothing.

## How could a provider choose how to count?

Today, Clear402 uses this local tokenizer for Qwen3 8B sessions on
Boumster. We propose letting providers choose a counting method for
each model they serve.

| Provider setup | How Clear402 could size the request |
| --- | --- |
| The provider already counts tokens | Ask its server to count the conversation before generating an answer. |
| The provider supplies a matching tokenizer | Count locally, as Clear402 does for Boumster. |
| Neither option is available | Estimate from the size of the request and allow extra room. Some requests that fit may be declined. |

The same model can have different limits on different machines. Even
the way a server formats tool descriptions can change the count. A
provider could tune those settings without asking every Goose user
to install new software.

## What happens when space runs out?

Clear402 can shorten the maximum reply to fit the available space.
If the conversation leaves no room for an answer, the Boumster session
rejects the request before reserving credits. Adding credits cannot
enlarge the context window.

Try a fresh conversation with a short summary, enable fewer tools or
choose a model with a larger window. You decide which parts of the
conversation to keep and which provider may see them.

[How metered pricing works](milestone-019.md){ .md-button }
[Read the technical proposal](https://github.com/trbouma/clear402/blob/main/docs/031-token-estimation-and-context-management.md){ .md-button }
