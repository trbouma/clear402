# 033 — The Economics of Inference Failure, Retries and Settlement Risk

**30 December 2026** · [Visitor overview](../website/milestone-033.md) · [Download the reconciliation (CSV)](../website/assets/033-claude-reconciliation.csv)

Goose Desktop made three attempts to review a document and produce a PDF. Clear402 settled 17 calls for 28,130 Inference Credits. OpenRouter recorded $0.688827 in Claude Sonnet 4.6 usage. The settled calls explain $0.281238 of that bill. **The remaining $0.407589 represents 59.17% of upstream spend.** None of the three attempts delivered the PDF.

[024](024-the-economics-of-prepaid-intelligence.md) compared the operator’s bill with customer charges. [030](030-the-economics-of-successful-task-completion.md) asked whether the work was useful. This case connects those questions. A provider can pay for generation that the gateway cannot deliver, and a customer can pay for useful steps without getting the requested result.

## Three attempts at one assignment

We used unmodified Goose Desktop, a prepaid Clear402 Session API Key and Claude Sonnet 4.6 through OpenRouter. The model could request tools to read the source and check local PDF software. Each completed model response could settle separately. The client then sent the tool results back for another turn.

| Attempt | Per-call ceiling | Settled calls | Input tokens | Output tokens | Credits charged | Where work stopped |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 10,000 | 6 | 26,943 | 609 | 8,999 | Input estimate exhausted the next call’s budget |
| 2 | 10,000 | 4 | 17,380 | 668 | 6,217 | Four responses reached the output limit |
| 3 | 30,000 | 7 | 38,543 | 899 | 12,914 | Four requests timed out |
| **Total** | | **17** | **82,866** | **2,176** | **28,130** | **No completed report** |

Token counts cover settled calls only. All 17 receipts reported zero cached input tokens. Repeated text alone gives no assurance of a cache discount.

## Reconcile the two records

We grouped the operator’s OpenRouter usage export by the three runs and compared it with Clear402 receipts in the same UTC windows. All dollar figures are USD. We excluded a $0.000072 Mistral entry. The export groups usage by minute, so the windows include the last observed failure even when the corresponding generation began in an earlier minute.

| UTC on 30 December | OpenRouter usage | Cost of settled calls at listed rates | Difference |
| --- | ---: | ---: | ---: |
| 16:48–16:49 | $0.089964 | $0.089964 | $0.000000 |
| 17:09–17:13 | $0.357528 | $0.062160 | $0.295368 |
| 17:17–17:30 | $0.241335 | $0.129114 | $0.112221 |
| **Total** | **$0.688827** | **$0.281238** | **$0.407589** |

We priced the receipt counts using the [OpenRouter Claude Sonnet 4.6 rates](https://openrouter.ai/anthropic/claude-sonnet-4.6) for this comparison.

| Per million tokens | OpenRouter USD | Clear402 Inference Credits |
| --- | ---: | ---: |
| Uncached input | $3.00 | 300,000 |
| Cached input reads | $0.30 | 30,000 |
| Output | $15.00 | 1,500,000 |

The settled calls cost (82,866 × $3 + 2,176 × $15) ÷ 1,000,000 = **$0.281238**. Clear402 rounds each call up to a whole credit. At this rate sheet’s implied scale of 100,000 credits per dollar, 28,130 credits correspond to $0.281300. Rounding explains the $0.000062 difference. This scale describes the configured prices. We did not measure proceeds from credit sales, a market exchange rate or net profit.

## What the failures tell us

**Budget rejection.** The first attempt stopped before dispatching its next request. The earlier completed calls remained billable. The receipt-based calculation accounts for every dollar in that window.

**Output cutoff.** A revised [input estimate](031-token-estimation-and-context-management.md) let Claude process the document. The remaining per-call budget allowed 3,192 output tokens. Four failures each recorded 8,654 input tokens, 3,192 output tokens and a finish reason of `length`. At the uncached rates, each cost $0.073842. Four times that amount exactly matches the second window’s $0.295368 difference. Repeating the same request left the same output constraint in place.

**Timeout.** Raising the ceiling to 30,000 credits allowed 16,319 output tokens. Goose confirmed that ReportLab was installed. On the following step, Clear402 logged four 180-second timeouts. The window’s $0.112221 difference is consistent with upstream work during those attempts. We cannot assign a precise cost to each timeout or establish when upstream generation stopped from minute totals alone.

The session temporarily showed its entire 162,182-credit balance as reserved. Clear402 held the token while the request was pending. After the last timeout, all 162,182 credits were available again and zero were reserved. The seven completed calls had already settled. Releasing a reservation and reversing a settled payment have different effects.

We subsequently raised Claude’s inference timeout to 600 seconds and the corresponding proxy read timeout to 690 seconds. The three runs predate that change. They do not establish whether a longer wait would deliver the report.

## Implications for an inference provider

At these rates, settled usage tracked the cost of successful calls closely. Across the whole experiment, the operator incurred about **$2.45 in upstream usage per 100,000 credits charged**. This single, failure-heavy assignment cannot establish a sustainable selling price. With zero completed reports, it also gives no finite cost per completed report.

For a production pilot, measure three things separately.

1. **Cost per attempt.** Correlate upstream generation identifiers with settlement outcomes and retry groups. Retain token counts, cache reads, finish reasons and timing without recording documents, credentials or payment proofs.
2. **Cost per delivered result.** Track completed assignments alongside settled calls. Include attempts that failed, and distinguish a tool response from the final artifact the user requested.
3. **Exposure to retries.** Recover an existing result before starting another paid generation. Check uncertain settlements before releasing funds. After a deterministic cutoff, change the work or the allowance. After a timeout, check upstream status where possible and bound automatic retries.

A useful follow-up would separate drafting the review from rendering the PDF with a local tool. Compare completion rate, elapsed time, upstream spend and customer charges against a single long generation. Use results across representative tasks to set a retry policy and margin before adjusting the credit rate.
