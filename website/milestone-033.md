---
title: The Economics of Inference Failure, Retries and Settlement Risk
description: Follow three attempts to create a PDF and see why the OpenRouter bill included work that never appeared on the customer’s Clear402 receipt.
---

# 033 — The Economics of Inference Failure, Retries and Settlement Risk

**Who pays when an AI spends three minutes writing an answer that never arrives?**

We asked Goose Desktop to review a document and save a PDF. Claude Sonnet 4.6 read the material and checked that the computer had software to create the file. Then the conversation appeared to stall.

After three attempts, we had **17 completed calls and no PDF**. Comparing the customer’s receipts with the provider’s bill explained why that distinction matters.

## What each side paid

The customer used a prepaid [Session API Key](milestone-029.md). Clear402 charged for completed responses, including the steps that helped Goose prepare the review. OpenRouter also recorded usage while the agent was trying to finish.

| What stopped the attempt | Customer paid in Inference Credits | OpenRouter cost in USD |
| --- | ---: | ---: |
| The next request exceeded its budget | 8,999 | $0.089964 |
| Claude ran out of room to answer | 6,217 | $0.357528 |
| Clear402 stopped waiting for an answer | 12,914 | $0.241335 |
| **Total** | **28,130** | **$0.688827** |

At the rates in effect, the 17 completed calls explain about **28 cents** of the **69-cent** bill. That leaves **41 cents**, or **59% of the provider’s spend**, outside the settled calls.

## Why retrying got expensive

On the second attempt, Claude could write up to 3,192 output tokens. It reached that limit four times. Each try used the same number of tokens and cost about 7.4 cents at the listed rates. Together they explain the entire gap for that attempt.

On the third attempt, we tripled the spending ceiling. Claude now had room for a much longer answer, but Clear402 stopped waiting after three minutes each time. About 11 cents of upstream spend remained unexplained by completed calls. The bill groups usage by minute, so we can estimate the cost associated with those timeouts only for the group.

## Did the customer lose the reserved credits?

**No.** While the last request was pending, the balance showed 162,182 credits reserved and zero available. After the timeout, all 162,182 were available again. The customer still paid for the seven earlier responses in that attempt.

## What we would change

After a cutoff, asking for a shorter section could accomplish more than repeating the entire request. An agent could save the review first and use local software to turn it into a PDF. If formatting fails, the draft survives.

For a provider deciding what to charge, the important question is how much work it takes to deliver the result, including failed attempts. This was one difficult assignment. Its failure costs are worth measuring again across everyday tasks before setting prices.

[Download the three-attempt comparison (CSV)](assets/033-claude-reconciliation.csv){ .md-button }
[Read the full analysis](https://github.com/trbouma/clear402/blob/main/docs/033-the-economics-of-inference-failure-retries-and-settlement-risk.md){ .md-button }

See also [The Economics of Prepaid Intelligence](milestone-024.md) and [The Economics of Successful Task Completion](milestone-030.md).
