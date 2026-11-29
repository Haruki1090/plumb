# A process eval: the harness's own regression test

Decision: on 2026-11-29 the owner asked for plumb to be able to check the quality of its own
development process, in the way a software factory checks its line. The owner said that changes
made through trial and error do not seem to take effect, and asked whether skills fire when they are
needed. The owner's merge into `main` is still the gate.

## The problem

A change to the card, a skill description or a playbook changes how sessions behave. Before this
spec there was no repeatable way to see that.

- **`plumb-trigger-eval`** answers one question: does one skill fire on a prompt. It stops at the
  first tool that is not a `Skill` call. It cannot see a playbook read through `Read` or `Bash`, a
  delegation's `model`, the worker-rules line, or the `judge:` and `playbook:` lines.
- **The 2026-11-28 and 2026-11-29 card changes** were each decided by a throwaway A/B in a scratch
  directory, rebuilt by hand each time. That A/B caught two regressions before they shipped:
  - a card wording that stopped delegation;
  - a `judge:` line that dropped once a second line was added.

## End state

- `evals/process/` holds the corpus:
  - a small fixture repository, `fixture/`, a Python package with a planted off-by-one and its
    tests;
  - `cases.csv` with the columns `id,prompt,due,checks`:
    - `due` is the playbook file a correct session opens, or `-` when none is due;
    - `checks` is a `;`-separated list drawn from `delegates` (the session hands code to a subagent
      with `model` and, for a listed type, the worker-rules line), `judge` (a `judge:` line in the
      reply) and `skipline` (a `playbook: skip:` line).
  - The cases are the ones the 2026-11-29 A/B ran: `shape`, `inv`, `bug`, `recur`, `tiny` and
    `feat`.
- `bin/plumb-process-eval` (`scripts/process-eval.py`) runs the cases against one or more arms.
  - `--arm <name>=<plugin dir>` names an arm; it is repeatable.
  - `--reps N` sets the runs per case per arm. `--jobs N` sets how many run in parallel.
  - `--model`, `--effort` and `--max-budget-usd` are passed to `claude -p`.
  - Each run gets a fresh copy of the fixture. The installed plumb is disabled with `--settings`, so
    only the arm's `--plugin-dir` loads.
  - Raw streams are written under `--out`.
  - It prints the run count and the worst-case cost (runs times the budget) and refuses to start
    without `--yes`.
- The scoring is a pure function over a stream, separate from running, so it can be tested without
  a model.
  - **Opened:** a `Skill` whose name starts with `plumb`, or a `Read` or `Bash` that names a path
    inside the arm's plugin directory ending in `SKILL.md` or under `playbooks/` or `principles/`.
    A relative path counts once resolved against the run's working directory.
  - **The two lines:** `playbook:` and `judge:` are matched at the start of a line, after any leading
    quote, list, heading, number, bold or backtick markup.
  - **Delegation:** taken from the `Agent` inputs of the main session only.
  - **Output:** `results.jsonl` with one row per run, and a per-arm table on stdout. The table shows
    the right entry on due cases, a correct skip on the not-due case, each check's pass count, and
    cost.
  - `--score <out>` rescores an existing run directory without running anything.
- `docs/evals.md` (new, or a section in an existing evals document if one exists) says when to run
  it: after any change to `scripts/session-card.py`, a skill `description`, the router or a
  playbook's opening steps. It also says what a run costs. The 2026-11-29 runs cost about $0.2-1.8
  each, about $6 for 11 runs on Opus at high effort.
- `scripts/selftest.sh` runs the scorer's tests on trimmed recorded streams under
  `evals/process/streams/`. These are small hand-trimmed JSONL files, with no owner data and no
  absolute home paths, covering:
  - a `Bash` `cat` of a playbook;
  - a relative `cat`;
  - a `Read`;
  - a `plumb:` skill;
  - a non-plumb `playbooks/` path;
  - an Agent with and without `model`;
  - judge and playbook lines in plain, bulleted, bold and backticked forms.

## Acceptance

1. `bash scripts/selftest.sh` and `bash scripts/check-harness.sh` exit 0 with no new `NG` line, and
   `claude plugin validate .` passes.
2. `plumb-process-eval --score` on a directory of the 2026-11-29 raw streams gives the same counts
   as the hand scorer gave, with the relative `cat` counted as opened. Those counts are: main
   due-right 4/8; new 8/8, then 6/6.
3. A dry run (no `--yes`) prints the plan and cost bound and starts no session.
4. `docs/enforcement.tsv` gets a row for the scorer test if the repository records tests there.

## Not in this change

- Running the eval in CI. Each run is a real paid session.
- Real-transcript routing rates (needed versus fired, weekly). That is the next step, and it will
  reuse this scorer's definition of "opened".
