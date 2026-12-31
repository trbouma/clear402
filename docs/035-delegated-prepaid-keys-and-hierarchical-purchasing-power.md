# 035 — Delegated Prepaid Keys and Hierarchical Purchasing Power

**Status** — Architecture proposal. Clear402 supports individual funded sessions today. Creating child sessions, recalling branches and recovering a hierarchy are proposed capabilities. This brief introduces no API or credential changes.

[Visitor overview](../website/milestone-035.md) · [022 · Funded subagents](022-funded-subagents-and-the-distribution-of-purchasing-power.md) · [034 · Proof-Backed API Keys](034-proof-backed-api-keys.md)

## Decision

**Spending authority can branch. Withdrawal authority stays at the root.**

A **Credit Key** carries transferable proofs. A **Prepaid Key** authorizes spending from a session backed by proofs that Clear402 holds. A **Recovery Key** authorizes closure and collection of unspent value. A recovery credential alone cannot buy inference.

The hierarchy consists of funded sessions. Keys authorize operations on them. The root is the original session. A child has exactly one parent, one immutable root and the same credit identity as both. No session can join a different family. A session with zero available credits can still have funded children.

Clear402 checks possession of a credential. It cannot tell the original funder from someone holding a copy of the Recovery Key. One recovery credential per family gives the funder exclusive control only while the funder keeps it private.

[022](022-funded-subagents-and-the-distribution-of-purchasing-power.md) describes giving a worker an allowance it can carry between services. Here the funder wants the credits to stay with one Clear402 provider. The parent agent can assign work and a budget without handing over its own credential or giving the worker transferable ecash.

A delegation would create a funded child session with its own Proof-Backed API Key (PBAK), called a **Prepaid Key** in the interface. The parent receives only the child Prepaid Key to pass to the worker. Clear402 issues **no child Recovery Key**. Otherwise a parent with spending authority could delegate its entire balance, immediately close the child and collect a transferable Credit Key.

## Manage proofs, not accounts

**Purchasing power resides in unspent proofs. Keys confer authority. Session records establish custody and relationships.**

A child session needs a credential and dedicated backing. It requires no customer registration or permanent account. Clear402 must never keep a common pool of proofs and use a table of numerical entitlements to decide how much each worker owns. Even a perfectly balanced table could assign the same proofs twice.

| Record | What Clear402 uses it for |
| --- | --- |
| Encrypted Cashu proofs | Identify the specific notes backing each session and their denominations. The mint determines whether a proof is unspent. |
| Credential verifiers and session relationships | Determine who can act and where unused proofs must return. |
| Reservations, operation journals and receipts | Prevent concurrent use, reconcile interrupted exchanges and establish which operations settled. |
| Displayed balances and totals | Summarize the underlying state. A cached amount must never authorize spending or repair a shortfall. |

For a settled session, sum its current proofs. To determine what is available, exclude reserved or unresolved proofs. A displayed total reflects the last reconciled state. It does not establish that the mint will accept a proof today.

### What makes a split valid?

Suppose the parent holds 10,000 credits and delegates 3,000 with no fees or pending operations. If the notes divide exactly, Clear402 can assign 3,000 in existing proofs to the child and retain 7,000 in distinct proofs for the parent. Otherwise it must exchange the necessary notes at the mint and verify the replacements. In either case the child can spend only after Clear402 durably records both sets and removes the assigned or exchanged inputs from the parent’s spendable set.

Writing 7,000 and 3,000 into two balance fields while leaving all proofs with the parent fails this rule. Recall must also move the actual remaining proofs to the recorded parent, exchanging them when needed. A withdrawal must deliver the remaining value in valid proofs to the root Recovery Key holder.

### The reconstruction test

Could Clear402 discard every cached balance and rebuild each allowance from the encrypted proof sets, custody records and outstanding operations? A correct implementation can identify both the available proofs and any amount still awaiting resolution. Missing or ambiguous backing must block spending of the affected value until reconciled. A receipt, cached total or manual balance adjustment cannot replace missing proofs.

## Sharing, delegation and withdrawal

Giving two workers copies of a 10,000-credit Prepaid Key lets either worker exhaust the same 10,000 credits. Delegating 3,000 to a child leaves 7,000 available to the parent. The child and anyone holding a copy of its key share the 3,000 allowance. A parent can still recall unspent value. The allocation is revocable.

The provider can restrict where proofs go. It cannot prevent a holder from sharing a credential or passing along purchased results. A deployment that must restrict *who* uses a key needs a separate identity control.

## Delegation is the only way to distribute an existing allowance

A Prepaid Key holder may distribute session funds only by creating a new child Prepaid Key backed by part of the parent’s available proofs. Knowing another Prepaid Key does not authorize a transfer to it, even if both keys use the same provider and credit identity.

| Intended action | Required authority and destination |
| --- | --- |
| Give a new worker an allowance | Delegate to a newly created child under the same root. |
| Return or recall unused funds | Clear402 routes the remainder to the recorded parent. The caller cannot choose the recipient. |
| Move funds to an independently funded key | The root Recovery Key holder closes the hierarchy, collects the unspent balance as a Credit Key and uses it to fund a compatible session. |

A parent that wants to give a different worker the remainder must first recall the branch, wait for settlement and create a fresh child. It cannot redirect the return to an existing key. A root Recovery Key authorizes withdrawal through closure. Even its holder has no direct session-to-session transfer operation.

A top-up accepts separately supplied funds. It cannot pull value from another session using that session’s Prepaid Key. Apply this restriction to every funding, refund and recovery path, including retries.

## One funder, several workers

Suppose a funder deposits 100,000 Inference Credits, keeps the root Recovery Key and gives the coordinator the root Prepaid Key. The coordinator delegates 30,000 to research and 20,000 to writing. Research passes 10,000 of its allocation to a fact-checker.

| Session | Parent | Available after delegation | Settled spending | Left before recall |
| --- | --- | ---: | ---: | ---: |
| A · Coordinator | Root | 50,000 | 0 | 50,000 |
| B · Research | A | 20,000 | 6,000 | 14,000 |
| C · Writing | A | 20,000 | 4,000 | 16,000 |
| D · Fact-checking | B | 10,000 | 3,000 | 7,000 |
| **Total** | | **100,000** | **13,000** | **87,000** |

These are illustrative amounts with no pending settlements. Each row counts only that session’s own proofs. B can spend 20,000 after funding D. Counting the original 30,000 again would overstate the family’s purchasing power.

If A recalls B, Clear402 freezes B and D, settles outstanding work and returns their combined 21,000 to A. A now holds 71,000 and C still holds 16,000. Closing the root at this point would return 87,000 to the funder as a Credit Key.

## Conservation of value

For each root and credit identity, reconcile at every settled checkpoint.

~~~text
Confirmed deposits = settled charges + value withdrawn + sum of remaining session proofs
~~~

The example assumes no separate fees. Any fee charged to the allowance must appear explicitly in settled charges. Delegation, return and recall contribute zero to deposits, revenue and withdrawals. During settlement, count reserved value only once. Keep unresolved exchanges visible as pending until reconciliation. Never count both the tender and its replacement proofs.

A per-call limit applies to one purchase. An allowance limits the value available to a branch. A parent can recover that value for spending through recall, so the parent's own available balance is different from the total at risk if its key leaks.

## Authority and destinations

| Operation | Who may authorize it | Where the value goes |
| --- | --- | --- |
| Buy a service | The session’s Prepaid Key | The provider receives the charge. Change stays in that session. |
| Delegate | A Prepaid Key with delegation enabled | A new direct child of that session |
| Return | A child Prepaid Key | Its branch closes and unused value goes to its recorded parent |
| Recall | A parent Prepaid Key for a direct child, or the root Recovery Key for any descendant | The closed branch’s recorded parent |
| Recover all | Only the root Recovery Key | The funder receives the remaining value as a transferable Credit Key |

Clear402 determines the destination from the stored relationship. A return or recall cannot name a wallet, sibling, unrelated session or another provider. An agent that retains a copy of a child key can still spend from that allowance. The child key alone gives no access to the parent’s or siblings’ proofs.

For the pilot, leave delegation disabled on existing keys. The funder opts in at the root. A parent may give a worker spending alone or also permit further delegation within inherited limits. A child cannot grant permissions its parent lacks. Ordinary clients need only the child Prepaid Key to purchase services. The coordinator needs explicit support to create and recall allowances.

The funder could inspect the whole hierarchy with the root Recovery Key. A worker needs its own available and reserved amounts and the status of its delegations. Session identifiers establish relationships but grant no authority. Keep the root Recovery Key outside agent prompts, tools and configuration.

## Moving proofs safely

1. **Authorize the split.** Check the parent credential, delegation policy, ancestor state and a positive whole amount within available funds. Preserve the mint, unit and keyset. A child can only inherit or narrow permitted services and spending limits. Bound recursion depth and child count.
2. **Reserve once.** Bind a durable operation identifier to the parent, amount and child credential registration. Serialize against competing spends, top-ups, recalls and closure. Reject conflicting retries. A lost reply must allow the caller to recover the same allocation without creating a second child.
3. **Partition the backing.** Assign disjoint proofs of the exact amounts or use a recoverable mint swap when denominations require it. Journal the operation before contacting the mint. Keep uncertain proofs reserved until reconciled. Never expose the underlying notes to the agent.
4. **Publish together.** Commit the parent remainder, child proofs, parent and root identifiers and credential binding together. Activate the child only after verification. Record the split as an internal allocation with zero service revenue. Use the existing encrypted session storage and derive balances from proofs.
5. **Run independently.** Each worker discovers compatible services and spends from its own session using ordinary API authentication. For the initial design, accept external funding only at the root so a third party cannot accidentally deposit into a branch controlled by another funder.

## Recovery when work is still running

Persist the closing state at the affected branch before enumerating descendants. Every new operation must check ancestor state so a racing delegation cannot escape closure. Block new work there while allowing in-flight settlements and recovery to finish. Other branches can continue during a partial recall.

Resolve outstanding purchases, top-ups and proof swaps through their original journals. A reservation can cover more than the final charge. Wait for verified change or cancellation before releasing value. If settlement is uncertain, show recovery as pending. A missing worker or a timeout alone cannot establish that funds are unspent.

Close descendants first, combining each remainder exactly once. Coordinate overlapping returns, recalls and root closure so a closed parent cannot be reactivated. Disable spending credentials for closed sessions. Preserve a replayable result for authorized recovery. Repeating a completed root close returns the same refund, or confirms zero remaining. Only a caller presenting the root Recovery Key can collect it. Returning or recalling a branch never exposes a refund token, including through result replay.

The root secret authorizes Clear402 to traverse durable session records. It cannot recreate missing proofs. Recovery still depends on provider custody, intact records and mint availability.

## Acceptance criteria for a pilot

- In a test copy, remove cached balances after a split, a purchase and a recall. Rebuild each session’s available and reserved amounts and compare the actual proof sets for overlap.
- Exercise both an exact partition and a mint exchange. Interrupt the exchange after mint acceptance but before local commit. Verify the child stays inactive and the parent cannot reuse the inputs. Resume the journal and verify each replacement is assigned exactly once.
- Inject a duplicate proof or inflate a cached balance. Verify neither can increase spendable value.
- Present two unrelated valid Prepaid Keys for the same credit. Reject any attempt to move funds between them by transfer, top-up or redirected refund. Verify both balances remain unchanged.
- Compare two copies of one key with two independently funded children. Verify copying creates no allowance. Reject a child trying to enable delegation for itself or obtain a Recovery Key.
- Deplete the root’s own balance by delegation. Verify the root can still recover the children’s unspent funds and that no Prepaid Key can read the withdrawal result.
- Reproduce the example, including the nested recall, and reconcile 13,000 spent plus 87,000 recovered against 100,000 deposited.
- Reject child withdrawal, cross-branch access, arbitrary return destinations, excess allocation and delegation beyond policy. Leave existing single-session credentials and recovery unchanged.
- Race a purchase against delegation and a nested delegation against root closure. Each proof must have exactly one owner or one pending operation.
- Interrupt a mint swap, lose a delegation reply and retry a completed recall. Verify no duplicate child, lost change or double refund.
- Recover with only the root Recovery Key after a worker disappears. Include a pending charge, an exhausted child and a fully depleted hierarchy.
