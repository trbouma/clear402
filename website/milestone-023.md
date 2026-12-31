# 023 — The Complete Lifecycle of a Funded Agent

**What happens when an AI coding assistant runs out of money?**

Goose made one last edit to a retro arcade game, saved the file and
asked for another answer. This time, its balance was zero.

> 0 Inference Credits available

The user added another **100,000 Inference Credits** and typed
`/balance` in the same open terminal. Goose saw the new funds and
continued working when asked. Ten paid calls later, it stopped at zero
again.

**Goose had a fresh allowance and the entire conversation so far.**

What happens when the work finishes first? Goose built
[The Curious Corner](#the-curious-corner) for **11,200 credits**.
The user [took the remaining 88,800 back to OakGate](#taking-the-change-home).

This experiment used a modified Goose client that held its own change.
In the [later session test](milestone-029.md), unmodified Goose used a
Prepaid Key and Clear402 held the change.

## The first 100,000 credits

The user gave Goose a [Credit Key](concepts.md) from OakGate worth
**100,000 Inference Credits**. Goose used it to buy answers from
Qwen3 Coder through Clear402. Clear402 connected to OpenRouter, so
Goose never needed the operator’s OpenRouter API key.

| What the user asked for | Paid calls | Credits spent | Credits left |
| --- | ---: | ---: | ---: |
| Build a retro space shooter | 3 | 15,169 | 84,831 |
| Improve the game | 10 | 84,831 | 0 |
| **Total** | **13** | **100,000** | **0** |

The game gained glowing ships, laser effects and glowing stars.
It still had problems with the start screen and enemy movement.
The allowance controlled the cost. The user still had to judge the game.

## How the change paid for the next answer

The first answer cost **1,825 credits**. Clear402 returned the answer
and a replacement Credit Key worth **98,175 credits** in change. Goose
saved the change and used it to pay for the next answer. It repeated
that process until there was no change left.

Why did a simple request to improve the game cost so much? On each
turn, the model read instructions, earlier work and tool results.
During the revision, about **96% of the model tokens went toward
reading**. Only about 4% went toward writing new output.

## How the first allowance ran out

The user allowed up to **10,000 credits per call**. Each model token
read or written normally cost one credit. In this pass-through trial,
Clear402 covered usage above the approved charge.

- On the next-to-last call, Qwen used 10,234 model tokens. The charge
  stopped at 10,000 credits.
- On the last call, Qwen used 10,516 model tokens. Goose had only
  6,415 credits left, so that was the entire charge.

Goose could still apply the edit it had just purchased. It could no
longer buy another answer from that allowance. No one had to revoke
a key, change an account setting or watch for a bill.

## The second 100,000 credits

The user supplied a new Credit Key from OakGate and asked Goose to
fix the start screen, collisions and enemy movement. There was no need
to restart Goose, repeat the original assignment or provide a new API key.

| What happened | First allowance | Second allowance |
| --- | ---: | ---: |
| Credits supplied | 100,000 | 100,000 |
| Paid calls | 13 | 10 |
| Model tokens read | 95,962 | 124,958 |
| Model tokens written | 8,373 | 1,236 |
| Credits left | 0 | 0 |

The second round’s first and last payments were just **90 seconds apart**.
Goose changed six lines in the game file, mostly to adjust where shots
register a hit. The start screen and enemy movement still needed work.

## Why did the second allowance go so quickly?

Goose kept the game file and the conversation about it. Each time it
asked for another answer, Qwen received instructions, earlier exchanges
and information from the coding tools. **About 99% of the model tokens
in the second round were input.**

On the last call, Qwen read 13,944 tokens and wrote just 56. Reading
alone was enough to reach the 10,000-credit limit. That happened on
all ten calls. The total across both allowances was **200,000 credits
for 23 paid calls**.

## Keep the work. How much history do you need?

Before topping up, it’s worth asking what the next answer needs from
the previous conversation. If the decisions matter, continuing in place
may be useful. If the next job is one small repair, try starting a new
conversation in the same project with a short handoff.

For example, the next instruction could be *“The start screen stays
visible after I click Start. Check the visibility rules in index.html,
fix that one problem and verify the game starts.”*

## The Curious Corner

**What if reading the conversation were free?** For a new assignment,
the user gave Goose 100,000 Inference Credits and an empty folder.
The brief was to build a playful personal homepage called *The Curious
Corner* that could run offline from a single HTML file.

Goose checked the new price before buying each answer. The same model,
Qwen3 Coder through OpenRouter, now cost four credits for every token
it wrote. Clear402 charged nothing for input, whether Qwen had seen it
before or was reading it for the first time.

| Paid answer | Tokens written | Credits spent | Change returned |
| --- | ---: | ---: | ---: |
| First | 4,371 | 10,000 | 90,000 |
| Second | 300 | 1,200 | 88,800 |

The first answer would have cost 17,484 credits. The user’s **10,000-credit
limit per call** kept that charge down. Goose paid for the second answer
with the change. Qwen read 6,267 tokens on that call, including 6,208
from its cache. Only the 300 tokens it wrote counted toward the bill.

Goose finished the homepage for **11,200 credits**. The user typed
`/balance` and saw exactly what the two Clear402 receipts predicted.

> 88,800 Inference Credits available

The homepage was a different task from repairing the game. We can see
what each answer cost, but these two projects alone cannot tell us how
much starting fresh saves.

## Taking the change home

The user chose to put the change back in their wallet. Goose copied the
remaining **88,800 Inference Credits** to the Mac clipboard as a single
[Credit Key](milestone-025.md) in Bech32m format. In OakGate, the user
chose **Scan → Paste from clipboard**, checked the amount and accepted it.

Clear Brazil exchanged the credits for fresh ones. Two seconds later,
OakGate recorded the full **88,800 credits**. There was no fee.

| Where the allowance went | Inference Credits |
| --- | ---: |
| Supplied by OakGate | 100,000 |
| Spent building the homepage | 11,200 |
| Returned to OakGate | 88,800 |
| Left in Goose | 0 |

Goose set the credits aside before copying them. While the cash-out was
pending, Goose could no longer spend the credits. If the clipboard was
cleared, the user could copy the same token again. The user should
confirm the cash-out in Goose only after OakGate accepts the credits.

Both projects ended with zero credits in Goose. The arcade game used
its entire allowance. After the homepage was finished, the user
got **88.8% of the allowance back** to fund another project.

[Read the full brief and payment breakdown](https://github.com/trbouma/clear402/blob/main/docs/023-the-complete-lifecycle-of-a-funded-agent.md){ .md-button .md-button--primary }
[Explore context and cost](milestone-020.md){ .md-button }
[Explore funded subagents](milestone-022.md){ .md-button }
