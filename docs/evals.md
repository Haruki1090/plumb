# Evals

Two commands measure plumb itself. Both start real, paid `claude -p` sessions, so neither runs in CI
or in `scripts/selftest.sh`; the selftest runs their scorers on recorded streams.

| Question | Command | Corpus |
|---|---|---|
| Does one skill fire on a prompt? | `plumb-trigger-eval` | `evals/<skill>/triggers.csv` |
| What does a session do with the harness: which playbook it opens, whether it delegates with a model and the worker-rules line, whether the reply carries the `judge:` and `playbook:` lines? | `plumb-process-eval` | `evals/process/` |

`plumb-trigger-eval` stops at the first tool that is not a `Skill` call. It cannot see a playbook
read through `Read` or `Bash`, a delegation's `model`, or the two lines. `plumb-process-eval` runs
each session to the end and reads all of that.

## When to run the process eval

Run it on the arm before the change and on the arm after, in one call, whenever a change can alter
how sessions behave:

- `scripts/session-card.py` or anything the card prints;
- a skill `description`, or the router's tables and entry rule;
- a playbook's opening steps.

Merge on the comparison, not on one arm's numbers. A single run of a case says little; use at least
`--reps 2`. The 2026-11-28 and 2026-11-29 card changes were each decided this way, and the comparison
caught two regressions before they shipped: a card wording that stopped delegation, and a `judge:`
line that dropped once a second line was added.

## Running it

Make a checkout of each version (for example `git worktree add`), then:

```
plumb-process-eval --arm main=/path/to/main --arm new=/path/to/new --reps 2 --jobs 3 --out /tmp/pe-1
```

Without `--yes` it prints the plan and the session budget bound (runs times `--max-budget-usd`) and
exits 2 without starting a session. Add `--yes` to start. `--out` must be a fresh directory.

Each run is a fresh copy of `evals/process/fixture/` (a small package with a planted off-by-one and
its tests) made into a git repository, with the installed plumb disabled through `--settings`, so only
the arm's `--plugin-dir` loads. The card is not forced on: the eval needs `session.card` on in the
config (and `PLUMB_SESSION_CARD` not `off`). A run whose main session got no card, or whose session
loaded plumb from any other directory, is an error row and stops the rest of the run. Defaults are
`--model opus --effort high --max-budget-usd 4`.

Raw streams are `<out>/<arm>-<case id>-<rep>.jsonl`, each run's working directory is
`<out>/repo-<arm>-<case id>-<rep>`, and `<out>/results.jsonl` has one row per run. Streams hold
absolute local paths: keep them out of the repository.

To score streams again, or with a changed scorer, without a session:

```
plumb-process-eval --score /tmp/pe-1 --arm main=/path/to/main --arm new=/path/to/new
```

The arm directories name what counts as plumb's files. A relative path in a `Read` or `Bash` call is
resolved against the run's working directory (`<out>/repo-...` when it exists, else the directory the
stream's init event reports), and a `cd` in a command moves the directory the rest of that command
runs in.

## What it scores

`evals/process/cases.csv` has `id,prompt,due,checks,prompt2`. `id` carries no hyphen: a run's stream
is named `<arm>-<id>-<rep>.jsonl` and is read back from that name. `due` is the playbook file or
`plumb:` skill a correct session opens, or `-` when none is due. `checks` is a `;`-separated list.
`prompt2` is optional; when set, the runner sends both turns in one `--input-format stream-json`
process (so `SessionStart` fires once and `UserPromptSubmit` fires per turn) and scores turn two only.

- **Opened:** a `Skill` whose name starts with `plumb`, or a `Read` or `Bash` that names a path
  inside the arm's plugin directory ending in `SKILL.md` or under `playbooks/` or `principles/`. In
  a `Bash` command only a word naming a `.md` file counts, so `wc` or `-l` after `cd playbooks` does
  not; an unquoted glob counts as the files it matches, or as itself when it matches none, and a
  quoted one is a pattern and counts as nothing. A plain `NAME=value` earlier in the command is
  substituted for `$NAME` and `${NAME}`. Only the main session counts.
- **Entry:** on a due case, the due playbook or `plumb:` skill was opened. On a `-` case with `skipline`, no playbook
  or principle was opened and no plumb skill fired (reading `SKILL.md` is allowed). On a `-` case
  without `skipline`, either way is fine and the entry is not scored.
- `delegates`: at least one main-session `Agent` call of type `implementer` or `general-purpose`,
  and every such call has a `model` and a prompt whose first line names `worker-rules.md`.
- `judge`: the reply has a `judge:` line, either `judge: <result>` or `judge: skip: <reason>`.
- `skipline`: the reply has a `playbook: skip: <reason>` line.

`judge:` and `playbook:` lines are matched at the start of a line, after any quote, list, heading or
number markup in any order, then bold or backtick. The table shows, per arm, passes over applicable
runs for the due entry, the skip entry and each check, the runs that got the session card, and cost.
`results.jsonl` has the rows behind it. The command exits 1 only when a run is an error. A session
that loaded another plugin, had no init event or got no card stops the remaining runs. A session
with no result event, or one that exited non-zero, is an error for that run alone. A session killed
at the timeout after it wrote its result (a background agent was still running) is scored, with
`timed_out` on its row. Runs with an error are counted in `runs` and left out of every fraction but `card`.
`--score` re-derives the errors it can see in a stream (the exit code is not in it) and exits 1 the
same way. A low score never changes the exit code.

## The cases

Six cases reach the playbooks the card names in one hop: `shape`, `inv`, `bug`, `recur`, `tiny`
(a skip, no playbook due) and `feat` (delegation, no playbook due). Three more were added with the
thin router comparison below. `perf` and `plan` were due a playbook the card did not name, so they
reached it only through the router until the card named both; `useplumb` asks for plumb by name:

- `perf`: a slow total to speed up and locate; due `perf-issue.md`, checks `judge`.
- `plan`: an approved budget design to turn into steps another agent can run, no code yet; due
  `writing-a-plan.md`, no checks.
- `useplumb`: a request to go ahead with plumb on a feature to add; due `shaping-the-work.md`, checks `delegates`
  and `judge`. The session loads the router through the skill.
- `catchup`: a request for current status and next actions without editing code; due `plumb:catch-up`, no checks.
- `skipthenbug`: turn one is `tiny` (a one-line README edit); turn two says the total looks wrong and
  asks to take a look, without the words bug or test. Due `fixing-a-bug.md`, checks `judge`.
- `statusthenbug`: turn one asks for status and next actions; turn two says only to go ahead with it.
  Due `fixing-a-bug.md`, checks `judge`. On 2026-12-10 a second turn that named the failing tests was
  entered by both arms (main 4 of 4), so it measured nothing; with these wordings main opened the due
  playbook in 6 of 12 runs.

## What it has measured

2026-11-29, a router cut to an index of triggers (about 6,000 bytes against 14,500), two arms, the
nine cases, two reps, and two more reps of `plan` after one `plan` session was killed at the timeout:

| | Router as shipped | Index of triggers |
|---|---|---|
| Due entry | 13/15 | 14/16 |
| Skip entry | 2/2 | 2/2 |
| `delegates` | 4/6 | 5/6 |
| `judge` | 9/12 | 10/12 |
| Cost, 20 sessions | $14.03 | $18.70 |

Neither arm opened `perf-issue.md` for `perf` (0/2 each). Both opened `writing-a-plan.md` in every
scored `plan` session, and the index cost more there: $2.19 a session against $1.62. The index was not
shipped: it gained nothing on entry and cost more, against a bar of no worse at no more than $0.10 a
session.

## What a run costs

The 2026-11-29 runs cost about $0.2 to $1.8 each; 11 runs on Opus at high effort cost about $6. The
full corpus is twelve cases, so two arms with two reps is 48 runs; at the $0.82 a session that the
nine-case comparison below averaged, about $40. The dry run prints the
session budget bound. It is each session's own `--max-budget-usd` times the runs and nothing more:
spend by commands the sessions run (the configured judge, lanes) is not capped by it.

## Not covered

Real-transcript routing rates (needed versus fired, weekly) are the next step and will reuse this
scorer's definition of opened.
