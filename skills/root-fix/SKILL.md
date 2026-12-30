---
name: root-fix
description: Clears a backlog of defects by cause. Use when asked to fix bugs without naming one ("fix the root causes", "clear the bug backlog", "fix these bugs together so they stay fixed", "gen'in kara naoshite"). Not for one named bug (playbooks/fixing-a-bug.md) or an agent's own mistake (plumb:failure-to-rule).
---

# Fix a backlog by its causes

**One session takes one cause, makes it unable to happen, and closes every item it explains with one
pull request.** The owner says one sentence. Choosing the cause, the hypothesis, the brief and the
guard are yours; never ask the owner to write them.

It stops at a ready pull request. It authorizes no merge, deploy or message; it may close only the items
and records that steps 1 and 5 say to close. The repository's and the owner's instructions name the
tracker, where a cause record is kept and how an item is closed. Without them, use the forge's issues and
keep the record in `plumb-path run`; only sessions on this machine see it, so elsewhere run one at a time.

```
- [ ] 1 Read the last results
- [ ] 2 Choose one cause, claim it
- [ ] 3 Tell the owner in three lines
- [ ] 4 Repro all, design, guard, fix
- [ ] 5 Close, and leave the result for the next session
```

## 1. Read the last results, close what landed

Read every claimed cause record and the five newest closed ones (step 5 writes them). None yet: go to 2.

- A claimed record whose pull request landed: close its `fixed` items, then the record.
- A claimed record whose pull request was closed without landing: release its items, then close the record.
- A claimed record with no pull request, whose session has ended or has not touched it for a day: the same.
- An item reported against code that already holds an earlier guard, with the same cause, means **that
  guard was too weak**. Take this cause first, whatever its size, and move its guard up one rung (step 4).

## 2. Choose one cause

1. List the open items by title and next action only. Leave out whatever is in progress, belongs to
   another claimed cause, or waits on a deploy, a date, another person or a ruling. Drop what already
   landed or has a pull request (`plumb:lead`, step 2), and an item that did not reproduce in this
   environment and has nothing new written on it since.
2. Group provisionally by "would one change remove these together". Shared files, functions and tests
   are the clue; the same screen or the same wording is not.
3. Take the three groups with the most items and the most harm (wrong amounts, lost work, wrong
   person sees it, cannot proceed). Read those bodies in full. With more than ten, the explorer role
   reads them and returns one row per item.
4. For each group write the cause as one sentence and check it **by reading the code**; reproducing
   comes in step 4. Record `path:line`, the items it explains, the items it does not, and what you
   would see if it were wrong. An item it does not explain leaves the group. When an item's body
   names a cause, check that one first.
5. Skip a group when another live session, open pull request or claimed cause holds one of its items or
   files. Record what you could not check as unchecked, not as clear.
6. Take the group with the largest items x harm. Two confirmed items, or a cause that returned, are
   enough. With neither, claim the most harmful single item the same way, fix it by steps 1-6 of
   `playbooks/fixing-a-bug.md`, where the kept repro is guard enough, and end at a ready pull request here.
7. One neighbouring cause in the same files may join when both fit one reviewable pull request. Two
   causes at most, each with its own hypothesis and guard.

**Claim it before any code.** Search all closed records for this cause's files; a match may be a returned
cause (step 1). Write the cause record (cause, evidence, items, files, claim time), then list the
claimed records again, from the list and not from a search index. If another claim shares one item or
one file, the later claim time yields (same time: the larger record id yields): rewrite your record for
another cause, **renew its claim time, and list again, until nothing overlaps**. Do not ask the owner about
an overlap. If no group and no single item is free, close your record, say so and end the session.

## 3. Tell the owner, in three lines

The cause, how many items it closes, and what will stop happening, without code names. Do not wait for
an answer. Ask once, with a pick and its reason, only when the design in step 4 changes what users see
or what is stored.

## 4. Repro, design, guard, fix

1. **Repro every item** (`playbooks/fixing-a-bug.md`, step 2). One that does not reproduce leaves the
   group with the steps you tried: that is not proof it is gone, least of all when this environment
   lacks the real data, model output or timing.
2. **Design the smallest change that makes the whole group impossible**: the architect role decides, and
   a separate seat attacks both the hypothesis and the design (`docs/role-map.md`).
3. **Put the guard in before the fix** and see it fail on the code as it was. Rung 1 is the fix itself,
   so there the repros from 1 do the failing and the passing, and it counts only when an attempt to write
   the old way fails: an entrance that can be bypassed needs rung 2 or 3 as well.
4. **Fix.** Another instance of the same cause belongs to this pull request, not to a new item, once it is
   on your record and the claimed records, listed again, show no one else holding it. A different cause becomes an item; narrow the guard by exactly that condition and
   write the condition on the item. If the work outgrows one pull request, land a part that
   stands alone and return the rest to the queue as `left`, with what you learned.

**When the group empties or the hypothesis falls**, write why on the record, release its items, close
the record and take the next group from step 2, once. A second fall ends the session with a report.

The guard, strongest first. **One of the first three is required for each cause.**

| Rung | The cause cannot return because |
|---|---|
| 1 Structure | The state cannot be built: one entrance, stable identity, one owner of the state |
| 2 Type, constraint, lint | Writing it fails (**principle-type-system-discipline**) |
| 3 Generated cases | A seeded check makes the orders or inputs nobody listed (`playbooks/properties-tests-cannot-reach.md`: the promise picks the tool) |
| 4 One example test | Only that example fails |
| 5 A sentence | Somebody remembers it |

Rungs 4 and 5 may be added, never counted. A rung 3 check runs long once by hand (500 cases in a row after
the fix) and short in CI, and prints its seed and case when it fails. A lint or CI rule that stops
everyone is drafted under the ratchet in `plumb:failure-to-rule`, for the repository's owners to
decide; until it lands it is not this cause's guard. When nothing the repository carries can build one of the
three, write why on the record, keep the repro as the test, and report the cause as `blocked`, not done.

Then review, checks and the pull request, by the repository's procedure and `plumb:open-pr`. When the
running app has to be compared with its base, `plumb:verify`.

## 5. Close, and leave the result

Done means all three: every item has one outcome with evidence; each cause has a rung 1-3 guard that
failed before the fix and passes after it; the pull request is ready. When the repository's procedure
stops the pull request at draft, record the reason and end there.

| Outcome | The item |
|---|---|
| `fixed` | Stays open until the change lands; the next session closes it (step 1) |
| `does not reproduce` | Closed only when you can name the change that fixed it; otherwise back to the queue with the steps tried |
| `another cause`, `left` | Back to the queue, released from this record |

The record stays claimed until its pull request lands.

Write on the cause record: the pull request; each item's outcome; items newly opened; time from claim to ready;
whether the hypothesis held and, if not, what would have shown it sooner; the guard's rung and path;
where this procedure did not fit.

- The agents' way of working let the cause in, not only the code -> hand it to `plumb:failure-to-rule`.
- The same misfit on two records -> propose one change to this skill through `plumb:reflect`. Never
  apply it yourself.
