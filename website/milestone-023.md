# 023 — The Complete Lifecycle of a Funded Agent

**What happens when an AI coding assistant runs out of money?**

Goose made one last edit to a retro arcade game, saved the file and
asked for another answer. This time, its balance was zero.

> 0 Inference Credits available

The next request stopped there. The user could decide whether the game
was worth another round of funding.

## One allowance, two requests for work

The user gave Goose a digital payment token from OakGate worth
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
and a new payment token worth **98,175 credits** in change. Goose
saved the change and used it to pay for the next answer. It repeated
that process until there was no change left.

Why did a simple request to improve the game cost so much? On each
turn, the model read instructions, earlier work and tool results.
During the revision, about **96% of the model tokens went toward
reading**. Only about 4% went toward writing new output.

## Two limits protected the allowance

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

## Would you give it more?

The next decision belongs to the person funding the work. They can
inspect the game, narrow the next request or give Goose another
allowance. This trial ended when the allowance ran out.

[Read the full brief and all 13 receipts](https://github.com/trbouma/clear402/blob/main/docs/023-the-complete-lifecycle-of-a-funded-agent.md){ .md-button .md-button--primary }
[Explore funded subagents](milestone-022.md){ .md-button }
