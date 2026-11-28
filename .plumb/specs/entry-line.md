# An entry line: the playbook is chosen in one visible step

Decision: the owner asked on 2026-11-29 to turn the problems the session card left open into
structure, taking what pstack does where it helps. The owner's merge into `main` is still the gate.

## The problem, measured

The 0.34.0 card (`.plumb/specs/session-card.md`) made the model write `model` and the worker-rules
line on its own, and write a `judge:` line in 4 of 5 headless runs (0 of 4 without it). Opening a
playbook did not move. The tally below counts every run of the 2026-11-28 A/B, including the first
card wording:

| Prompt | Card route to the playbook | Opened |
|---|---|---|
| tests fail (a bug) | absolute path in the card | 1 of 2 |
| where to change, no code yet (investigation) | router, then playbook: two hops | 0 of 1 |
| add a feature, design left open | router, then playbook: two hops | 0 of 3 |

Two things follow:

- **The miss is the second hop.** The only run that opened a playbook took the route the card names
  by path. The card asks the model to judge "non-trivial", open the router, and choose from it.
- **The count was mixed.** Some of those prompts are short, well-defined work, which the card itself
  says may skip a playbook. The tally does not separate a correct skip from a miss.

The one lever that moved a behavior in that run is a visible line with a `skip: <reason>` way out:
the `judge:` line. pstack gets the same effect from its first trigger: "First message: restate the
user's goal and the smallest change that meets it, then proceed."

## End state

- The card's entry paragraph is replaced, not added to. At the start of each task the model writes
  one visible line: `playbook: <file>`, then the goal and the smallest change that meets it, or
  `playbook: skip: <reason>` for short, well-defined work. The skip drops the playbook, not the
  roles. After a named playbook, the model reads it and copies its steps into the todo list.
- The card names the playbooks behind the router's most common rows in one hop, under one directory
  line: fixing a bug, investigation, shaping the work, refactoring, writing tests. Anything else
  goes to `SKILL.md`. The skill routes (PR, review, verify, queue) and prose stay.
- The card stays inside a recomputed rule 17 cap, using the rule's own formula.

## Measurement

"Opened a plumb entry" means one of the following, the same in the A/B scorer, `baseline.py` and
plumb-trail:

- a `Skill` call whose skill starts with `plumb`;
- a `Read` of a path under a plumb install or checkout that ends in `/SKILL.md`, or that lies under
  `/playbooks/` or `/principles/`;
- a `Bash` command that names such a path.

Prompts in two groups:

- **A playbook is due:**
  - an open-shaped feature (shaping the work);
  - "where would this change go, no code yet" (investigation);
  - a structure change that keeps behavior (refactoring);
  - failing tests (fixing a bug).
- **A playbook is not due:** a one-line documentation edit.

Arms:

- `main`: 0.34.0, loaded from a `main` worktree with `--plugin-dir`.
- `new`: this branch, loaded the same way.
- The installed plumb is disabled in both. Everything else matches the 2026-11-28 runs.

Two runs per prompt per arm, plus one feature run per arm, to recheck delegation.

## Acceptance

1. `bash scripts/selftest.sh` and `bash scripts/check-harness.sh` exit 0, with no `NG` line that
   `main` at `f2ec320` does not have.
2. In the `new` arm, the right playbook is opened in at least 6 of 8 due runs. The `main` arm is the
   baseline. In the not-due runs, the line reads `playbook: skip: ...` and no playbook is opened in
   either run.
3. Nothing that already worked regresses in the `new` arm:
   - the feature run is delegated with `model` and the worker line;
   - a `judge:` line appears in at least as many runs as in `main`.
4. If 2 fails, the card text does not ship. Report the measurement instead.

## Not in this change

A `Stop` hook that blocks a turn missing the line. It would change behavior where the card only
informs it, so it needs its own measurement: the false-block rate, and the cost of the extra turn.
Decide it after this result.
