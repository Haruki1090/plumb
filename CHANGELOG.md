# Changelog

All notable changes to plumb are recorded here. Versions follow Semantic Versioning.

## [0.44.0] - 2026-12-30

### Added

- `plumb:root-fix`: works a backlog of defects by cause from one sentence. It chooses and claims one cause, makes a
  guard fail before the fix (structure, type or constraint, or generated cases), and leaves a record the next session reads.

### Changed

- `plumb:lead` groups defects by cause before it assigns lanes. `playbooks/fixing-a-bug.md` asks for a guard stronger than
  one example test from the second defect of a cause. `plumb:retro` reads the cause records.
- The descriptions of `plumb:recall`, `plumb:retro` and `plumb:configure` lose their summary, not their trigger phrases, so
  the total stays inside the 7,700-byte budget.
- `scripts/check-harness.sh` fails on an unquoted description that holds `: ` or ` #`, which a YAML parser rejects or cuts.

## [0.43.0] - 2026-12-23

### Changed

- The lane brief has an `## Inventory` section: the kind of problem, the searches that list every instance, and each
  hit marked fix or leave, filled before Range. `plumb:lead` sends a review finding back widened to its kind.
  `plumb-lead-grade` (P5) and the lead rubric ask for the section, so a brief written from the older template fails P5.
- `plumb-lead-grade` P5 matches a brief's headings as whole lines. A heading only mentioned in the text no longer passes.

## [0.42.0] - 2026-12-23

### Added

- `plumb:visual-brief` explains one task, change or incident as a single HTML page led by figures. It ships
  `assets/kit.js` and `assets/kit.css` (thirteen icons, still figures, and eight interactive figures: sequence,
  flow, before-and-after slider, what-if, timeline, states, screen walkthrough, layered 3D), an example page, and
  `scripts/brief.py`, which builds the page into one file and fails it on a section without a figure, too much
  prose per figure, or more than three interactive figures. On a Japanese page it also fails phrases listed in
  `assets/words-ja.tsv`, long sentences, and compound terms that none of the page's sources contain. A reader
  with no context then reads the text for unnatural wording. `docs/writing-ja.md` J6 names more words to avoid.
- `plumb-doctor` asks a Rex `pane.driver` whether its server answers (`rex whoami --json`, NG when it fails), says whether the `pane.session.env` variable is set in the shell it runs in, and marks a value that is not a variable name NG.
- `docs/role-map.md` names Rex's lane label (`rex block rename`) for `plumb:lead`, and says Rex has no alert.
  `plumb:verify-init` names a terminal block as the drive for a TUI the repository has no driver for.
- `plumb-ledger` prices `claude-opus-5-6`, `claude-sonnet-5-6`, `claude-mythos-5-2`, `gpt-6.3-astra`, `opencode-go/deepseek-v4.1-flash-fast`,
  `opencode-go/glm-5.3-flash` and `opencode/deepseek-v4.1-flash` (Mythos from its launch, the last two from 2026-11-21 in the new version
  2026-12-22, the others from 2026-12-01). No priced row changes its cost.
- `plumb-ledger` prices `codex-auto-review` at an estimate ($0.20 input, $0.02 cache read, $1.20 output per MTok), marked `"estimated": true` in
  `assets/prices.json`, because OpenAI publishes no price for it. No priced row changes its cost.

## [0.41.1] - 2026-12-15

- Prevent the verification fixture from launching three nested selftest runs through doctor.
  Keep its checks for a valid file, a missing file and a directory.

## [0.41.0] - 2026-12-15

- Route native roles by runtime and expose explicit controls for planning, improvement and review.
- Audit role launches separately from declarations. Show failing selftest names in doctor.
- See [the local upgrade and verification notes](docs/releases/v0.41.0.md).

## [0.40.0] - 2026-12-10

### Added

- A `UserPromptSubmit` hook (`scripts/session-card.py --remind`, wired in `hooks/hooks.json`, one new `hook`
  row in `docs/enforcement.tsv`) adds a one-line entry reminder to each owner prompt, so a second task or a
  skip that turns into engineering work enters plumb again. It prints nothing when `session.card = off`,
  `PLUMB_SESSION_CARD=off`, `PLUMB_LANE` is set, or the prompt's first line names `worker-rules.md` or
  starts with `# Lane `.
- `plumb-entry-audit` counts lane sessions in a `lanes` column of their own, counts the turns that changed
  files or delegated and how many of those carry a `playbook:` line, and lists the `plumb:*` skills opened.
- `plumb-process-eval` takes `plumb:<skill>` in `due` and runs two-turn cases in one process (`prompt2` in
  `evals/process/cases.csv`), with three new cases: `catchup`, `skipthenbug` and `statusthenbug`.

### Changed

- The session card names `plumb:catch-up` for a status check or a next-action request, and allows
  `playbook: skip:` only for a one-line change, non-engineering work or a procedure the repository owns.
  The `SessionStart` hook prints nothing when `PLUMB_LANE` is set.

## [0.39.0] - 2026-12-05

### Added

- `plumb-pane` reads and waits on the state of an agent running in a Rex block, since `rex wait` returns
  only when a process exits and an interactive lane stays open. `plumb-pane status BLOCK...` prints each
  block's state, kind and message. `plumb-pane wait BLOCK...` returns when a block is `done` (exit 0),
  `blocked` (10), in `error` (11) or closed (3), and 124 when `--for` runs out; `--fresh` holds `done`,
  `blocked` and `error` back until the block has been seen `working`. `docs/role-map.md` and the comments in
  `scripts/plumb-config.sh` show Rex as a pane driver.

## [0.38.1] - 2026-12-03

### Changed

- `playbooks/running-a-plan.md`, step 0, no longer says the independence test of `playbooks/fan-out.md`
  fails on its own for a plan's tasks. It still forbids handing out at the same time tasks that share
  files or surfaces or feed each other, and now tells the reader to run the test on the pairs and not to
  assume its answer. Tasks that pass it leave plan execution for a fan-out, as before.

### Fixed

- `plumb-config` reads a long unquoted value in linear time. It cut the trailing comment and the trailing
  white space with two substitutions that an awk retries from every position of a long run of white space:
  a 20,000-space value took about 2 s on one machine. `scripts/agent-route.py` gives the parser 5 s and
  reads an empty value after that, so a rule that read such a key was off for that call. It now walks the
  value once and cuts once. `scripts/test-plumb-config.py` compares the output with the old program's in
  the C locale and a UTF-8 locale.

## [0.38.0] - 2026-12-02

### Added

- The PreToolUse hook on the `Agent` tool (`scripts/agent-route.py`) can refuse a call and send the work
  to a pane lane. It is off unless `pane.route.types` (subagent type names) and `pane.session.env` (the
  name of the environment variable the pane driver sets in a session it manages) are set. With
  `pane.driver` and `role.implementer` set and that variable non-empty, a call to a listed type gets
  `permissionDecision: "deny"`. The reason prints `pane.launch` and `pane.wait` verbatim, so the caller
  has the launch line at the moment it reached for a subagent. Two things let a call through: a line
  `pane: skip: <reason>` in the prompt (the visible skip), and `PLUMB_LANE` set in the environment (a
  lane's own subagents). Measured on one machine over 2026-11-18 to 12-02: with `pane.driver` and
  `role.implementer` set the whole time, main sessions started `implementer` and `general-purpose` work as
  `Agent` subagents 168 times in 69 sessions and as pane lanes in 16 sessions. `docs/role-map.md`, "When
  the hook refuses an Agent call"; one new `hook` row in `docs/enforcement.tsv`; `plumb-doctor` reports
  whether the route is on.

### Fixed

- The ledger records the advisor tool's requests. Claude Code's advisor tool sends the conversation to a
  second model, and a transcript holds that call's tokens only in `message.usage.iterations`, as entries of
  type `advisor_message`. The capture read the top-level numbers only, which are the sum of the `message`
  entries (169 of 169 messages measured), so the advisor's tokens were in no record, no total and no
  frontier share. Each `advisor_message` entry is now one record with its own model and tokens, role
  `advisor` (called by the main session) or `advisor_subagent`, and id `claude-advisor:<message.id>:<n>`.
  `plumb-ledger report` shows it under `advisor` and `advisor:subagent:<type>`; the agents table of
  `plumb-ledger views` gives it a row with no thread and no median, and the tasks table puts its cost on
  the caller's side. On the same machine and period this was 223 calls, 35.6M input tokens and 1.8M output
  tokens, all on one frontier model.
- The ledger prices the message that called the advisor. A message with several iterations carries a
  top-level `cache_creation` split that holds the first iteration's figures only, so the split did not add
  up to `cache_creation_input_tokens`, the cache writes were recorded as unknown and the request had no
  cost. When the top-level split is missing or does not add up, and every `message` iteration has both
  figures, and they sum to exactly the top-level total, the capture uses the summed split.
- Two copies of one request id that differ only because one has both cache writes unknown and the other has
  both known are not an id conflict. `plumb-ledger report` and `views` keep the known copy. A stored record
  is never rewritten: a request captured before this release keeps its unknown cost unless another copy of
  it (a fork or a resumed session) is captured with the split known. Within one capture run two known
  copies that disagree still conflict; across two runs each is compared with the stored unknown copy only
  (`docs/ledger.md`).

### Upgrade notes

- Sessions captured before this release are read only from their saved offset, so their advisor requests
  stay uncounted and the messages that called the advisor stay unpriced.
- An older plumb reads the two advisor roles as `main`. Update every reader of the store (other machines,
  the store's CI) before comparing role tables across versions.

## [0.37.0] - 2026-12-02

### Added

- `plumb-entry-audit` also counts the judge line: how many sessions changed files or delegated, and how
  many of those wrote a `judge:` line in the main session (counts only, never the line's text). A
  line inside a fenced block, a bare `judge:` and a `judge: skip:` with no reason do not count.
  `plumb:retro`'s `Entry fired` row names the judge share. The judge rule stays prose in
  `docs/enforcement.tsv`: a count measures it but fails nothing.
- `playbooks/writing-tests.md` names one more test that protects nothing, the stopwatch: a wall-clock bound
  standing in for a structural promise (does not wait, does not block). The hook-latency case under Fixed
  was one.

### Changed

- `assets/prices.json`: a new version `2026-12-02`, effective `2026-12-01T00:00:00Z`, prices `gpt-5.6-sol` at the
  OpenAI API's standard tier now that OpenAI's pages no longer list its promotional price ($5 input, $0.50 cache read, $30 output per MTok,
  against $4, $0.40, $20; $10, $1.00, $45 above 272K input tokens), read from OpenAI's pricing and model pages on
  2026-12-02. Every other model is copied forward unchanged, so no other cost changes; every priced row from 2026-12-01 UTC on
  carries `price_version` `2026-12-02` (a warehouse that merges on `id` replaces them). The promotion's end is taken as
  the end of 2026-11-30 UTC, from the pricing page as read on 2026-11-18; the page gave no time zone.

### Fixed

- `selftest` shows a failing suite's own `NG` lines (or its last 15 lines) under its `NG` line, instead of
  discarding them; a flaky failure used to leave no record of which assertion failed.
- The hook-latency case in the ledger selftest no longer fails on a busy machine: it checks that the hook
  returns before a slow capture has finished, and reports the hook's time (loose ceiling, p95 under 1 s)
  instead of asserting a 200 ms p95. `docs/ledger.md` no longer claims a 30 ms p95 for the hook.

## [0.36.0] - 2026-11-29

### Added

- `plumb:pr-review` asks "Did this come back?" before it returns: each BLOCK and FIX finding is searched for earlier
  occurrences of the same mechanism (failure records, review comments, fix commits), and a finding with
  two or more goes into a new `Recurring` section of the report and on to `plumb:failure-to-rule`.
  `plumb:retro`'s Numbers table counts recurring review findings and how many corrections ended in a
  check rather than a sentence, and its proposals prefer the check.
- Three process eval cases: `perf` (due `perf-issue.md`) and `plan` (due `writing-a-plan.md`) were
  due playbooks the card did not name, and `useplumb` asks for plumb by name (due
  `shaping-the-work.md`). `docs/evals.md` records the first comparison they were used for.
- The session card names two more playbooks: `perf-issue.md` for one slow thing to find and make
  faster, and `writing-a-plan.md` for turning an approved design into steps another agent can run.
  Measured against the card without them, three runs each: `perf` opened its playbook 3 of 3 against
  0 of 3, `plan` 3 of 3 on both, and `bug` and `tiny` were unchanged at lower total cost.
- `plumb-entry-audit --since <date>` reads this machine's Claude Code transcripts and prints, per plumb
  version, how often the entry fired in real sessions: the `playbook:` line, whether the named playbook
  was opened, skips followed by edits or delegation, and sessions that changed files with no line at
  all. It prints counts, playbook file names and session ids only, never prompt text; it reads the card
  only from the SessionStart hook's output, counts each session id once, and leaves out process-eval runs
  and sidechains. `plumb:retro`'s Numbers table gains an `Entry fired` row from it.

### Fixed

- `plumb-process-eval` no longer counts the words of a command run inside `playbooks/` (`wc`, `-l`)
  as opened playbooks, counts an unquoted glob as the files it matches, and follows `P=<dir>;
  cat $P/playbooks/...`. A session with no result event is
  an error for that run alone, as a non-zero exit already was; one killed at the timeout after it
  wrote its result is scored. Runs with an error are left out of the scored fractions, and the table
  shows how many there were.

## [0.35.0] - 2026-11-29

### Added

- The session card's entry is one visible line: the model writes `playbook: <file>` and the goal, or
  `playbook: skip: <reason>` for short, well-defined work, then copies the named playbook's steps into
  the todo list. The card names the playbooks for a bug, investigation, shaping the work, refactoring
  and writing tests in one hop, so the router is no longer a second step. The judge line closes each
  task that changed files or handed work out, in the final reply. Rule 17's cap is reset to 2,500 bytes.
- `plumb-process-eval` runs the cases in `evals/process/` against one or more plugin checkouts, each
  in a fresh copy of a small fixture repository, and scores what the session did: which playbook it
  opened (or that it opened none when none was due), whether it delegated with a model and the
  worker-rules line, the `judge:` and `playbook:` lines, and whether the card arrived. A run without
  the card or with the wrong plugin is an error. It prints the run count and the session budget bound
  (spend by commands a session runs is outside it) and starts nothing without `--yes`; `--score <dir>` rescores saved streams. The
  scorer's tests run in `scripts/selftest.sh` on recorded streams. See `docs/evals.md`.

## [0.34.0] - 2026-11-29

### Added

- A session card: a plugin `SessionStart` hook (`scripts/session-card.py`) prints the entry rule, the
  direct routes, each role resolved from the config, the worker-rules line and the judge rule into
  every main session, so they reach the model without the owner typing "plumb". It is built from the
  config each session; `session.card = off` or `PLUMB_SESSION_CARD=off` prints nothing, and so does
  any error. A session a brief started is told to skip it. `plumb-session-card` prints it.
- `plumb-prompt-weight` counts the card's bytes (computed, not executed), the doctor reports whether
  the card is on, and `plumb-check` rule 17 caps the card built from `scripts/fixtures/session-card.config`, with the plugin root replaced by a fixed token.
- `docs/role-map.md` "The session card", `docs/scope.md` (the `rules/pstack-models.md` row, taken as the
  session card), and two `docs/enforcement.tsv` rows.
## [0.33.0] - 2026-11-26

### Added

- `plumb-upstream-diff --unrecorded` also lists upstream harness adapters (`docs/harness/<name>.md`) and
  automation packs (`automations/<name>/`), so a new adapter page no longer goes unnoticed.
- Writing rules W21-W24 and J24-J27 (taken from upstream `technical-writing`): one mode per document,
  the condition before the step it guards, numbered steps for a sequence, and a count that is true at
  the commit that lands it, with the command that regenerates it.
- The router asks for a playbook's steps to be copied into the todo list (into the reply when the
  session has no todo tool), each line ending done or `skip: <reason>`.
- A plugin icon (`.claude-plugin/icon.png`), which `claude plugin validate` asked for.
- `docs/role-map.md`: with `worker.rules.types` set, the caller writes the worker-rules line itself and
  gives an `Explore` call its model. In auto mode a hook that rewrites an `Agent` call's input leaves
  the call without a classifier verdict and the call has to be sent again; with the line already there
  the hook changes nothing.
- `docs/enforcement.tsv` rows for the two new prose rules (the repro's SHA check, playbook steps as
  todo lines).

### Fixed

- `plumb:pr-review` stage D, `agents/pr-repro.md` (and its Codex sidecar) and the graph's worktree
  constraints: an isolated worktree starts at the default branch, so the brief names the SHA under
  review and the agent checks it out and confirms it before it writes a test. Without it, a repro could
  run on the base and refute a defect the pull request introduced.
- `plumb:verify` launches its agent by the plugin-qualified name `plumb:verifier`.
- Commands that read Claude Code's directory (`plumb-session-audit`, `plumb-doctor`,
  `plumb-worktree-audit`, `plumb-prompt-weight`) honour `CLAUDE_CONFIG_DIR`. plumb's own files stay
  under `~/.claude/plumb`.
- Rule 9 of `check-harness` no longer reports reserved test domains (`example.com`, `.invalid`,
  `.test`), the `x-access-token@github.com` URL form or public bot co-author identities as private
  names, so the check is green on `main` again.
- The tool is named `Agent`, not `Task`, in `docs/role-map.md`, `docs/cloud-setup.md`,
  `docs/openai-runtime.md` and `plumb:lead`.

### Changed

- `docs/scope.md` records the reading at pstack 0.15.48 (`005d8f6`, no upstream change since): the
  Claude Code adapter, the root Agent Plugins manifest, the November text cuts and Opus-first routing,
  and why each was or was not followed. `NOTICE` dates the reading 2026-11-26.

## [0.32.0] - 2026-11-24

### Added

- `[code_policy]` takes two more rule kinds. `comment-block` (with a required `min_lines`, at least 2)
  reports one finding per run of at least that many consecutive added comment-only lines; doc comments
  count. `commented-code` reports runs of added comment lines whose whole body is one statement of code
  (a call with nothing after it but `;` or a chained call, a keyword statement ending in `;`, `{`, `}` or
  a block colon with no two operands side by side, or an assignment), and never fires on prose that
  mentions code, on non-ASCII prose, on doc comments, TODOs or license lines. `#` is a comment marker only for a listed set of file types, a Python docstring is not a
  comment, and block state resets at a gap between added lines. Known misses are listed in
  `docs/project-contract.md`.
- `docs/writing.md` (W1-W20) and `docs/writing-ja.md` (J1-J23): numbered writing rules for prose a person
  reads, English and Japanese, with stable ids for citing in review. The router's reporting paragraph and
  index, and `playbooks/opening-a-pr.md`, point at them. `docs/writing-ja.md` is the one file in Japanese.
- Rule 16 of `check-harness`: the description values of every skill the model can invoke stay within
  7,700 bytes (7,675 today). It accepts only a one-line plain or simply quoted description and a
  one-line invocation flag, and reports any other form and any repeated frontmatter key as NG, so the
  total cannot be undercounted.

### Changed

- `playbooks/shaping-the-work.md`: when a description could name more than one problem, list the
  candidates with the name practitioners give each and the sign that separates them, and cite a source
  only after opening it.
- `NOTICE` records the upstream read at pstack 0.15.48 (`005d8f6`); `docs/scope.md` records `reframe`
  (folded into `shaping-the-work`), `unslop` (ported as the writing rules) and the rule-to-enforcement
  table that landed in 0.31.0.

## [0.31.0] - 2026-11-23

### Added

- Two principles, read through the index like the rest: `principle-explain-the-number` (the decision a
  measured number is for, seven questions about it, and what a reported number carries) and
  `principle-attack-the-premise` (a second fix on the same assumption refused by the same gate stops
  the fixing and tests the assumption). `playbooks/perf-issue.md`, `playbooks/hillclimb.md` and
  `playbooks/fixing-a-bug.md` name them where they apply. The principle count is 25.

- `plumb-lane stale`: lists running cockpit lanes whose latest recorded activity (last event, worktree
  HEAD commit, report file) is older than `--factor` times the median start-to-collect time of that
  kind of work (`--default-minutes` until `--min-samples` attempts exist). Read-only; `--strict` exits
  1 when a lane is stale.
- `plumb-decision-log <log> --start "<label>"` marks where a run begins in a shared log, and
  `--audit` resolves every commit, pull request and file the log cites: `resolved`, `missing` or
  `unchecked`, exit 1 on any `missing`. A word with a slash and no known extension is a reference only
  when it exists.
- `plumb-check-pr-body`: mechanical checks on a pull request body (required sections and their
  order, length, fenced blocks over 15 lines, empty sections). `plumb-pr-watch <n>`: one pull
  request's state as one word and one exit code; unknown data is `pending`, never `ready`.
- `plumb-upstream-diff`: NOTICE records the upstream commit last read; the command lists what
  changed under the upstream path since then, and `--unrecorded` lists upstream items `docs/scope.md`
  does not name.
- Code-policy exceptions take two optional columns, `expires` (`YYYY-MM-DD`) and `approved_by`. An
  expired row stops suppressing and is reported as `expired-exception`. Three-column files behave as
  before.

- `plumb:verify-init` gives a repository its first `[verify]` contract: it finds how the repository
  starts, drives and observes itself, writes the table and one feature of the map, and claims nothing
  it did not see run. `plumb:verify` gains a map-keeping pass (on the trusted base only; every
  `unowned` path gets an owner or a reason; each feature ends `clean`, `changed` or `blocked`), and
  the `verifier` agent gains three constraints (drive only an instance seen answering, confirm
  evidence after `down`, stop only what it started).
- Four skills for the owner's side of the work: `plumb:catch-up` (what changed, every waiting
  decision in a form one reply settles), `plumb:recall` (a topic across sessions, each thread tagged
  from a checked fact), `plumb:reflect` (at most five changes from one session, routed by layer,
  applied only after approval) and `plumb:help` (answers and hands back the prompt; never starts the
  work). Each has trigger-eval rows.

- Two playbooks, bringing the count to 26: `playbooks/designing-a-run.md` (work no playbook fits:
  a predicate a command decides, the verifier and its baseline before the work, units that end
  VERIFIED, NOT VERIFIED or INCONCLUSIVE) and `playbooks/properties-tests-cannot-reach.md` (one
  promise, the tool the question chooses, a mutation seen to fail, a coverage record).
- `repo.production_branches` in the project contract names the branches whose merges belong to the
  owner. With the key in the base branch's contract, `plumb:lead` may merge a lane's pull request
  into a branch that is neither listed nor the default branch, once an independent verdict names the
  current head and `plumb-pr-watch` reads `ready`; it reads the merge back and records it. Without
  the key it stops at a ready pull request, as before.
- `worker.rules.types`: when set, the Agent hook starts the prompt of each listed subagent type with
  a line pointing at `docs/worker-rules.md` (the brief is the bar, block only on what can be shown,
  never loosen a check, report commands and exit statuses). Unset, the hook changes nothing new.
- `plumb:configure` settles roles, pane driver and stack tool in the config file, showing the diff
  before it writes. `docs/guide/` holds five pages for the person working with plumb: a first hour,
  how to ask, recipes, overnight runs, pitfalls.

- `docs/scope.md` records the second reading of upstream: a decision for every upstream skill,
  principle, agent and guide page, and dated notes where the first record is no longer true.

- `plumb-enforcement` and `docs/enforcement.tsv`: each hard rule, where it is stated, and whether a
  check, a hook, a command or only prose holds it. `plumb-doctor` prints the counts.
- `plumb-sidecar-agents-check`: each Codex agent file names its `agents/*.md` source and that file's
  hash; the harness check fails when a source changed and its condensed copy did not.

### Changed

- The router asks for each reported claim to be marked measured, inferred or guessed, and for a check
  the session can run to be run rather than handed to the owner.
- `principle-fix-root-causes`: a guard is a fix only when the state it handles is legitimate; a cause
  that took digging gets a proposed always-on signal.
- Playbooks gained short rules: `investigation` (answer "why" from the record), `fixing-a-bug` (two
  independent failures make a repro; the repro is committed before the fix; no test beats a bad one),
  `writing-tests` (assert an error's kind; pair a negative with a positive), `fan-out` (results carry
  the commit and the method; a gap is not a pass), `writing-a-plan` (unit / live / perf boxes and four
  parallelism questions) and `autonomous-run` (four conditions before a loop runs unattended).
- `principle-gate-claims-on-evidence` gives a safety claim a rung (said, pointed, walked, ran,
  reproduced). `opening-a-pr` asks Blast Radius for the one fact that makes the change safe and its
  rung, lists where a text search does not reach, and puts a harness change in its own pull request.
  `landing-a-stack` adds re-verification by kind of change, a definition of noise, a reach check
  before merging, and a per-repository ledger of review-bot patterns. `prototype` describes racing one
  brief across model families with a judge and grafting. `evaluating-an-agent` checks blinding by
  machine and scores procedure from the transcript. `docs/role-map.md` says when work goes up a tier.
  `plumb:retro` mines reverts and review comments for unlabelled repeats.
- `autonomous-run` ends a long run's report with an Attention section written by the judge role
  from the log and the report, or a `skip:` line when there is none.
- `plumb:lead`: the reviewer seat blocks only on a problem it can show at the head; loosening a gate
  needs the verifying seat's proof and the coordinator's countersign; an item that already has a fix
  is verified, not rebuilt.

## [0.30.0] - 2026-11-23

### Added

- `plumb-code-policy report` reads a `[code_policy]` table from the project contract and reports
  comments and pattern rules (for example effect hooks and lint suppressions) on lines a branch
  adds, minus an exceptions file. Report mode exits 0; enforce mode exits 1 on findings. Comment
  detection is a documented line-local scan; precise detection is left to the project's linter.

## [0.29.0] - 2026-11-23

### Added

- Cockpit mode resolves work kinds through configured roles, generates and checks
  lane briefs, and records attempts, acceptance evidence, and holds in an append-only
  run log. Route demotions persist across runs and can be cleared by the owner.

## [0.28.0] - 2026-11-20

### Added

- `plumb-ledger capture --sweep` reads the OpenCode databases of other accounts too: besides the default
  one, every `<accounts root>/opencode/*/opencode/opencode.db` (the accounts root is
  `CLAUDE_ACCOUNTS_HOME`, else `~/.claude-accounts`), by name, a path listed twice only once. Each
  database keeps its own watermark, so none is read again from the start or captured twice. Only a
  missing default database is reported as `missing`. A database that cannot be read no longer stops the
  others: every database is swept, their rows and watermarks are kept, and the sweep still fails once
  (the first failure, exit status 1) as before. The tables and columns read, and `mode=ro`, are unchanged.

## [0.27.1] - 2026-11-18

### Changed

- `assets/prices.json`: `gpt-6.2-sol` ($2 input, $0.10 cache read, $10 output per MTok) and
  `gpt-6.2-astra` ($8, $0.40, $40) are added to the existing version `2026-11-10`, each at the OpenAI
  API's standard tier with cache write at 1.25x input, a long-context tier above 272K input tokens, its
  own `checked` (2026-11-18) and `source`. They go into the existing version, not a new one, because the
  models are new (first seen 2026-11-18) and their price has not changed since launch: no priced row
  changes and no `price_version` changes; the Codex rows that were unknown become known.

## [0.27.0] - 2026-11-17

### Added

- `plumb-stalled`: lists every open pull request by how long it has waited and on whom. Each one gets
  exactly one state: `verified-not-ready` (a draft whose body vouches for its current head, by
  `--verified-pattern`), `ready-unmerged`, `draft-idle` (no real commit for `--idle-hours`, default 2)
  or `draft-active`. A base merge is not work and does not reset the clock. With `--promoted-ref` it
  also lists merged pull requests whose merge commit is not in that local ref; what git cannot decide
  is `unknown`, never an empty list. It calls no model, keeps no state, fetches nothing and writes
  nothing; a forge that is unreachable gives `remote: unavailable` and exit 0.
- `plumb:lead` names `plumb-stalled` in triage, to see what already waits on the owner before new
  lanes start.

## [0.26.0] - 2026-11-16

### Added

- `plumb-run-view`: turns the `plumb:lead` ledgers in `plumb-path run` and the pull request facts from
  the forge into one JSON document: per ledger the lanes (state, since when, the linked pull request
  with its checks), what is done by fact, the events in time order, and what remains. It calls no model,
  keeps no state and caches nothing; a forge that is unreachable gives `remote: "unavailable"` and exit 0.
  An item is linked to a pull request only by its `ref` cell (`pr:<number>`, `branch:<name>`) or by an
  item that is wholly `#<number>` of a pull request, never by a number read out of prose. The
  `evidence` cell is never printed.
- `plumb:lead` writes a `ref` column on its ledger (the lane's branch, then its pull request) and
  names `plumb-run-view` as the way to see the queue again after compaction or on resume. A ledger
  without the column still reads and still grades.

## [0.25.0] - 2026-11-16

### Fixed

- `plumb-ledger watch` stopped recording for good once the directory it was started in was removed (a
  worktree, for example): every sweep's child process failed to start, and `capture.log` said only
  "exited without an answer". `watch` now changes into the ledger directory, `run` and `watch` start
  the sweep in the ledger directory when the caller's is gone, and the log names the error type.
- A Codex subagent's rollout was refused with "multiple native sessions in one transcript", because it
  repeats its parent's `session_meta` after its own, and its usage was never recorded. That header is
  now accepted and the thread is recorded as `role = subagent` with Codex's `agent_role` as
  `agent_type`. Any other second identity is still refused.
- A rollout refused by one plumb version was never read again unless the file changed. The sweep index
  keeps the version that refused it, and another version reads it once more.

### Added

- `state/last-sweep.json` (time and failures of the last sweep by `run` or `watch`), and a
  `plumb-doctor` line that is NG while the last sweep failed and counts the refused Codex rollouts.
- `plumb-ledger views`: the README has "Where the cost was spent" (pull request branches, base
  branches, other branches, ambiguous, unknown, with shares) and, with `--prs`, the cost of the whole
  period per merged pull request. `--base-branch NAME` names base branches for a run without `--prs`.
  `plumb-ledger prs` keeps `merged_at`.
- `plumb:retro` reads those two before the per-task costs.

## [0.24.0] - 2026-11-14

### Added

- `docs/role-map.md` names two optional things a `pane.driver` may offer: a label on a pane (display
  text that changes neither the agent's state nor any wait) and an alert to the owner. A playbook uses
  each only where the driver's installed instructions describe it; a driver without them changes
  nothing.
- `plumb:lead` puts every ledger line for a lane on that lane's pane label, so the owner can read a
  lane's state (review round, PR) from the pane list without opening the ledger, and raises the
  driver's alert with anything that goes up to the owner, never for a lane that only finished.

## [0.23.2] - 2026-11-11

### Fixed

- `plumb-ledger watch` kept running on the plumb version that started it. After an upgrade the old
  process still held `watch.lock`, so the new version, started by the session-start hook, exited with
  "already running" and the old one went on recording with its old price table (seen on a laptop: 0.22.1
  still running three days after 0.23.1 was installed). The watch now writes its pid and plumb version
  into `watch.lock`. A newer plumb that finds an older version there sends it SIGTERM, takes the lock
  within 10 seconds and prints `watch: replaced <old> (pid <pid>) with <new>`. The same or a newer
  version, or a lock with nothing in it, is left alone as before.
- `plumb-doctor` run inside a repository that has a project contract (`.plumb/project.toml`) reported
  "selftest is failing". The selftest cases that narrow `PATH` also read the contract of the directory
  they were started from, so a contract whose `verify.up` or `verify.down` names `node` failed with
  "node does not resolve". `scripts/selftest.sh` now runs from inside its own sandbox, outside any
  repository.

## [0.23.1] - 2026-11-11

### Fixed

- `docs/cloud-setup.md` told a setup script to put `CLAUDE_CODE_SUBAGENT_MODEL` in the `env` object of
  `~/.claude/settings.json`. That does not work: measured in a cloud session on Claude Code 2.1.322,
  the variable does not reach the session from that object (other names do), so a subagent that names
  no model kept running on the main session's model. The section now says to set it as a real
  environment variable of the session, in the environment's own settings. No code changed;
  `plumb-doctor` already reported the variable as unset in that case.

## [0.23.0] - 2026-11-10

### Added

- `plumb-ledger views`: an agents table (`agents.md`, `agents.csv`), one row per role, agent type and
  model, with threads, requests, cost, share, and the median context of a thread's first request and of
  its largest. `plumb:retro` reads it to find subagent types that run on the main thread's model.
- A `PreToolUse` hook on the `Agent` tool (`scripts/agent-route.py`): a call to the built-in Explore
  subagent that names no `model` gets the alias in `role.explorer.model`. Any other call is left as it
  was, and no permission decision is written. The environment variable `CLAUDE_CODE_SUBAGENT_MODEL`
  reaches other subagents that name no model but not the built-in Explore (measured on Claude Code
  2.1.322).
- `plumb-bootstrap --explorer-model`, `--implementer-model` and `--bulk` write the role keys, and
  `plumb-doctor` reports `role.explorer.model`, `role.implementer.model` and
  `CLAUDE_CODE_SUBAGENT_MODEL`.
- `docs/role-map.md`: "How a subagent's model is decided", "The design role", and the rule not to switch
  the main model in the middle of a session.

### Changed

- `assets/prices.json`: a new version `2026-11-10` (same `effective_from` as `2026-11-09`, listed after
  it, so it wins) adds `claude-fable-5-2` ($8 input, $0.20 cache read, $40 output per MTok) and corrects
  `claude-sonnet-5-5`'s cache read from $0.20 to $0.10. **This changes the cost of rows that were
  already priced**: Sonnet 5.5 rows from 2026-08-22 on cost less by their cache-read share, and every
  row from that day on now carries `price_version` `2026-11-10` (a warehouse that merges on `id` replaces
  them). Sonnet 5.5 rows before 2026-08-22 keep their version. Prices checked 2026-11-10 against the
  Claude API pricing page.

## [0.22.2] - 2026-11-09

### Changed

- `assets/prices.json`: a new version `2026-11-09` (effective 2026-08-22) copies every model of
  `2026-10-30` unchanged and adds `gpt-6.1-terra` ($1 input, $0.05 cache read, $5 output per MTok),
  `gpt-5.6-luna` ($0.20, $0.02, $1.20) and `gpt-5.6-sol` ($4, $0.40, $20), each at the OpenAI API's
  standard tier with cache write at 1.25x input, a long-context tier above 272K input tokens, its own
  `checked` and `source`. It is a new version because Luna's 2026-07-30 cut and Sol 5.6's promotional
  price from 2026-08-21 did not hold for the whole of `2026-10-30`; Luna's and Sol 5.6's rows before
  2026-08-22 stay unknown.

## [0.22.1] - 2026-11-04

### Changed

- `assets/prices.json`: OpenCode Go's `opencode-go/deepseek-v4.1-flash` ($0.15 input, $0.003 cache read,
  $0.60 output per MTok), `opencode-go/deepseek-v4-pro` ($0.66, $0.022, $1.98) and `opencode-go/glm-5.3`
  ($1.40, $0.26, $4.40), at Go's Off-Peak list price, each with its own `checked` and `source`. Peak
  hours (2x) are not modelled. Rows of these models had an unknown cost; they are now priced. No listed
  price changed.

## [0.22.0] - 2026-11-04

### Added

- `plumb-ledger records --since <day> --until <day> [--out <file>]`: every request of the period as one
  JSON line, oldest first, for a warehouse table keyed by `id`. A line holds the allowlisted fields
  and three more: `cost_usd` (the list-price cost as an exact nine-place decimal string, `null` when it
  cannot be known, never 0), `price_version` (the price version that priced it) and `conflict` (the
  id has copies that disagree). It reads the local records and the store as `report` does, writes
  nothing in the ledger directory, keeps the store's cache in a temporary directory unless
  `--store-cache` names one, and exits 2 with nothing written when a set store cannot be read.
- `assets/bigquery/requests.schema.json`: the BigQuery schema of those lines (tested against them).
- `docs/ledger.md`: "Records for a warehouse", with a staging load and a `MERGE` on `id` for BigQuery.
- `plumb-ledger run -- COMMAND`: runs Codex or OpenCode with the terminal left to it, passes SIGINT,
  SIGTERM and SIGHUP on, and when it ends runs `capture --sweep` and, with `ledger.export = on-stop`,
  `export`. Its exit status is the command's (128 + the signal for a signal; 127 when it cannot start).
- `plumb-ledger watch [--interval <seconds>]` (default 300): the same sweep and export on an interval for
  as long as it lives, one per ledger directory (`watch.lock`; a second one exits 0 at once). For a
  cloud session's session-start hook, so a run cut short by the container's reclaim loses at most one
  interval.
- `docs/cloud-setup.md`: "Codex and OpenCode in a cloud session", setup-script lines that put
  `plumb-ledger` on PATH, add the session-start hook for `watch` to `~/.claude/settings.json` and a
  rule for starting Codex and OpenCode to `~/.claude/CLAUDE.md`, each safe to run twice.

## [0.21.1] - 2026-11-03

### Changed

- `assets/prices.json`: `claude-opus-4-8` ($5 input, $0.50 cache read, $25 output per MTok; the cache
  writes are the version's 1.25x and 2x) and `gpt-6.1-sol` ($2 input, $0.10 cached input, $10 output
  per MTok, cache write at 1.25x input, and above 272K input tokens the whole request at 2x input and
  cache and 1.5x output), each with its own `checked` and `source`. Rows of these models had an
  unknown cost; they are now priced. No listed price changed.

## [0.21.0] - 2026-11-02

### Added

- `plumb-ledger capture --sweep`: captures the other runtimes on the machine from their default
  locations, as a capture source next to `--hook-input`, `--transcript` and `--transcripts`.
  Codex rollouts are read from `$CODEX_HOME/sessions` and `archived_sessions` (every `*.jsonl`
  below them), OpenCode from its SQLite database (`$OPENCODE_DATA_DIR/opencode.db`, else
  `${XDG_DATA_HOME:-~/.local/share}/opencode/opencode.db`). A location that is not there is reported
  as `missing`, not as an error. Claude is not swept.
- The `opencode` runtime. The adapter opens the database read-only (`mode=ro`, `query_only`), queries
  only `session_v2` and `session_message` and only the columns it needs (the credential and account
  tables are never named), and records one row per completed assistant message: `output` is the
  visible output plus reasoning, the cache write goes to `cache_write_5m` (`cache_write_1h` is 0),
  the model is `<providerID>/<id>`, a subagent session is a `subagent` row of its root session, and
  repository and branch come from the HEAD reflog of the session's directory at the message's time.
  A watermark per database with a ten-minute lookback reads only what is new; repeats are dropped by
  id and different tokens for an id are a conflict. Usage OpenCode keeps only in session totals
  (title generation, compaction) is not captured.
- `ledger.runtimes` (default `claude,codex,opencode`): the runtimes a sweep reads. Unknown names are
  ignored with one stderr line.
- A sweep index for Codex, `state/codex/sweep.json`: a rollout whose size and mtime are unchanged is
  not opened, and one the normalizer refuses is marked `failed`, counted, logged once per change and
  not retried until it changes.
- `docs/ledger.md`: the sweep, the OpenCode adapter and what it does not capture, and a scheduled
  job for a laptop (a macOS LaunchAgent and a `crontab` line running `plumb-ledger capture --sweep;
  plumb-ledger export` every 15 minutes).
- `assets/prices.json`: `opencode/deepseek-v4.1-flash-free` at 0 (OpenCode's free tier), with its own
  `checked` and `source`. A model may carry these keys; they override the version's for that model.

### Changed

- With `ledger.capture = on`, the Stop hook's background capture runs the sweep after the Claude
  capture, in the same process under the same lock. A failure in the sweep never fails the Claude
  capture or the hook (it leaves a line in `capture.log`), and with `ledger.export = on-stop` the
  swept sessions are exported at the end of the turn too.
- `capture --runtime codex --transcripts <dir>` reads every `*.jsonl` below `<dir>`, recursively and
  sorted by path; for Claude it stays the direct files of `<dir>`.
- `remote_session` of Codex and OpenCode records is the cloud session id only when
  `CLAUDE_CODE_REMOTE=true` (the process runs in that session's own container), else `null`. Claude
  records keep the rule of 0.20.0.
- A Codex rollout seen again under another path (Codex moves old ones to `archived_sessions/`) is
  matched to its session through the state kept for its file name, so the rows already captured are
  not counted twice.

## [0.20.0] - 2026-11-02

### Added

- `plumb-ledger views --since <day> --until <day> --out <dir>`: time, cost and model per task as
  tables the store can show on GitHub. It writes `README.md` (totals, coverage, every unknown count),
  `tasks`, `days` and `models` as Markdown (the 50 costliest rows and the count of the rest) and CSV
  (every row, RFC 4180), and `sessions.csv`. The same records give the same bytes, only the
  generated files under `--out` are replaced, and nothing is pushed.
- Active time per task. Time is measured per session (main transcript and subagents together):
  two consecutive requests at most `--gap-minutes` apart (30 by default) are one stretch, the
  interval is credited to the task of the later request, and a longer gap counts nowhere. The span
  is shown beside it.
- Capture records `remote_session`, the cloud session id the runtime exposes
  (`CLAUDE_CODE_REMOTE_SESSION_ID`, reduced to the part after the first underscore; null for a local
  session or a malformed value). It is the id a `Claude-Session:` commit trailer carries. It is
  recorded only for the running session's own transcript and its subagents (the record's `session`
  equals `CLAUDE_CODE_SESSION_ID`); other transcripts read in the same run get null. It joins the
  allowlist; records captured before have no field and read as null.
- Session-to-pull-request attribution: with `--changes <jsonl>` (repeatable), a request the branch
  rule leaves without a pull request (no pull request on its branch, an unknown branch, or the base
  branch) goes to the one landed pull request its cloud session produced, marked
  `attribution = session`. A session that produced several leaves the request where it was and is
  counted as `session_ambiguous`. A request with no repository (a cloud session that started outside
  any checkout) is moved when its session produced exactly one landed pull request across all
  repositories, and takes that pull request's repository; `--repo` then filters on the repository a
  request was placed in.
- `docs/ledger.md`: the views, active time, session attribution, and the publishing in the store
  (an example daily workflow for the store, and the weekly retro).
- `plumb:retro` runs `views` for the week and keeps `views/<owner>/<name>/<ISO week>/` and
  `retro/<owner>/<name>/<ISO week>.md` in the store (the repository is in the path, so a store shared by
  several repositories keeps them apart); the next retro reads the previous week's note first.

### Changed

- `plumb-ledger report` and `views` compare repository names by one lower-case key everywhere (the
  record, `--prs`, `--changes`, `--rework`, `--repo`), and a task is shown under one spelling. `views`
  fetches the store into a temporary directory (or `--store-cache`) instead of the ledger directory. In `views`, a row whose requests are all unpriced shows no
  cost (empty in CSV, `unpriced` in Markdown) instead of 0.
- `plumb-ledger report` accepts `--changes` more than once and applies the session rule to a run
  that also has `--prs`; its landed split reads every file. The text gains one line, and the JSON the
  keys `session_attribution` and `unknown.session_ambiguous`, only when `--changes` is given.

## [0.19.0] - 2026-10-31

### Added

- `plumb:verify`: the skill a request to check that a change works, or did not regress against its
  base, reaches first (a dosa-kakunin request in Japanese is the same request). It drives the
  repository's own verification through its contract and never says pass: the best result is
  `no_diff`, "no regression found within the compared scope". `--dry-run` checks the contract and
  runs no project command.
- `agents/verifier.md` (no pinned model) and its Codex agent `plumb_verifier`: runs the base and the
  head with the project's own commands and procedure and records observation rows; it does not
  judge them.
- `plumb-verify compare`: the deterministic comparator (`regressed`, `incomplete`, `no_diff`; exit
  1, 3, 0; 2 for unusable input). It needs the run's manifest, so anything selected but not
  measured, an unmapped path or a scenario not run makes the result `incomplete`; a scenario that
  fails on either side is `incomplete`, never a pass and never a guessed regression. Ported from
  the first consumer's `compare.mjs`, whose recorded runs it reproduces.
- `plumb-verify plan`: the preflight (`runnable`, `invalid`, `unavailable`, `absent`, `partial`,
  `unresolved`, `untrusted_head`, `untrusted_base`). The base commit's contract is the trusted one,
  and its paths are resolved in the base commit's tree; the base is chosen without reading the head,
  and must be on an `origin` branch; a head that no `origin` branch contains is refused unless the
  owner allows it.
- `docs/verify-protocol.md`: the observation row, thresholds and rule formulas, the manifest, the
  comparator's output and the project command interfaces.
- `[verify] thresholds` in the project contract.
- `plumb-trigger-eval` reports first-skill recall: the target must be the first skill invoked.

## [0.18.0] - 2026-10-31

### Changed

- The work ledger attributes each request to the branch its directory's HEAD reflog names at the
  request's time (`attribution_source = reflog`), following later renames. Claude Code's
  `gitBranch` is the branch of the directory the session was launched in and does not follow `cd`
  (measured with `claude -p`), so a session launched outside the repository recorded `HEAD`, a
  branch switched away from and deleted in the same turn was gone at capture, and a `cd` into a
  worktree was attributed to the main checkout's branch. On the owner's store, 236 of 780 requests
  of one day (30% of cost) were `unknown` for these reasons. When the reflog cannot be read, the old
  rules apply; records already captured keep their `transcript` and `worktree_at_capture` values.
- Codex requests get a branch the same way from their `cwd` and time (they had none).

## [0.17.2] - 2026-10-31

### Fixed

- `plumb-doctor` reported a role routed to Codex as `ok` when the `codex` command resolved, even
  while it was logged out, so a cloud session read the judge as usable and its first call failed.
  A role whose command is `codex` now also has to pass `codex login status` (only its exit status
  is read), as `plumb-bootstrap` already checked.

## [0.17.1] - 2026-10-30

### Fixed

- `docs/cloud-setup.md` said each cloud session installs plumb fresh. An environment that caches
  its setup keeps the version installed when the script ran; the page now gives the session-start
  update and `/reload-plugins`.

## [0.17.0] - 2026-10-30

### Added

- `docs/cloud-setup.md`: plumb in a cloud session. The facts of a cloud container that change what
  plumb does there (a setup script cannot read saved variables or secrets, the container is
  reclaimed after idle with no reliable end-of-session event, the git proxy accepts branch pushes
  only and refuses GraphQL and numeric-id paths), the setup script's lines, attaching the store,
  and how to check a new session.
- `plumb-bootstrap`: run by a setup script after the plugin is installed. It writes the given keys
  (`--store`, `--capture`, `--export`, `--judge`) into a block it owns in `~/.claude/plumb/config`,
  idempotently and without touching other lines, then reports whether plumb is installed, the judge
  resolves and is logged in, the store answers and `plumb-doctor` passes. Problems are reported and
  exit 0 unless `--strict`.
- `ledger.export = on-stop`: with capture on and a store set, the Stop hook's background job sends
  that session's records to the store after capturing them, so a cloud session's records leave
  before its container does. `plumb-doctor` reports the mode.

### Changed

- The spec writes the cloud config from literal arguments, not environment variables, and lets the
  Stop hook export (`ledger.export = on-stop`) instead of a teardown step that would not run.

## [0.16.0] - 2026-10-30

### Added

- `docs/failure-taxonomy.md`: what counts as an agent failure, the record (an `agent-failure`
  issue or pull request carrying one `<!-- plumb:failure v1 {...} -->` block: code, kind, category,
  layer, evidence, origin), the codes C01–C15 each defined by a repository-independent mechanism,
  and which layer owns a fix.
- `plumb-ledger failures`: collects failure records over REST, page by page, keeping every record
  created in the period even when it was updated after it. A missing or malformed block is counted
  with unknown fields, never guessed.
- `plumb:retro`: the weekly look back for one repository (rework, cost, failures, coverage), ending
  in at most three changes, each with its owning layer and the number to watch. It stops with the
  failing command when a dependency is missing.
- `plumb:failure-to-rule`: one failure to the layer that stops it, a measurement decided before the
  change, and a draft change; a repository CI rule is proposed, never landed.
- `evals/improvement-loop/`: trigger cases for both skills, and a worked example taken end to end
  from a real failure (the "open a PR" routing fixed in 0.14.0, trigger recall 0.20 → 1.00).

### Changed

- The spec's failure record marker is `plumb:failure` (it was written `plumb-failure`, a shape
  check-harness and readers take for a command).
## [0.15.2] - 2026-10-30

### Fixed

- `scripts/test-ledger-cost.py` failed on macOS: the hook-latency case waited for the background
  captures to finish by reading `/proc`, which macOS does not have, so it appended its new lines
  while a capture was still running and found nothing left to read. The test's `python3` shim now
  marks when each run ends, and the case waits for those marks. The capture itself was not affected.

## [0.15.1] - 2026-10-30

### Fixed

- `plumb-doctor` took over a minute (81 s measured) because it ran the full selftest, which 0.14.0
  and 0.15.0 made slow (5 MB stress bodies, the ledger's latency and concurrency suites). Inside a
  session that sits near the two-minute command limit and shows nothing while it runs. Doctor now
  runs selftest in quick mode (`PLUMB_SELFTEST_QUICK=1`), which skips those suites with a visible
  `--` line; the full `scripts/selftest.sh` still runs them. Doctor also no longer repeats
  check-harness when selftest starts it. Measured: doctor 18 s, quick selftest 15 s, full selftest
  38 s (was 71 s).

## [0.15.0] - 2026-10-30

### Added

- `plumb-ledger changes`: one record per landed change of a repository and period, from GitHub REST
  and the local clone: the landing (merge, squash, rebase), attribution from the pull request's own
  commits (marked `incomplete` with a second source when the 250-commit list is cut short), classes
  from the contract's `ledger.classify` rules, and the `Fixes-PR:` line parsed with
  `plumb-check-fixes`'s grammar. Direct commits are separate records. A shallow clone short of the
  period exits 2 with the fetch it needs.
- `plumb-ledger rework`: the rework rate over a period for the contract's `required_authors`, with
  pending windows reported instead of counted clean and a fix listing several originals counted for
  each.
- Cost per task, opt-in with `ledger.capture = on`: plumb's first hook (`Stop`) captures each new
  request's tokens and attribution in the background, reading transcripts incrementally;
  `plumb-ledger capture` does the same by hand, for Claude Code and Codex. Records hold only an
  allowlist of fields and live in `~/.claude/plumb/ledger`.
- A versioned price table (`assets/prices.json`, checked 2026-10-30) with per-request long-context
  tiers; unknown models and missing tokens give unknown cost, counted.
- `plumb-ledger export`: pushes each session's records to the owner's private store
  (`ledger.store`) at `refs/heads/plumb-ledger/<runtime>/<session>`, idempotently and non-interactively;
  a failure keeps them pending. `plumb-ledger prs` and `plumb-ledger report`: unique task assignment
  (repository, head ref, pull request) and the weekly report with coverage.
- `plumb-doctor` gains a `ledger` block (capture on or off, the store preflight).
- `docs/ledger.md`.

### Changed

- The spec identifies a Claude request by `message.id` alone: every assistant record carries it and
  the copies of one request share it, while `requestId` is absent on many records (in one cloud
  session only 248 of 917 carried it), and mixing the two keys counts one request twice.

## [0.14.0] - 2026-10-30

### Added

- The project contract: one tracked file per repository (`project.toml` under the checkout's
  `.plumb/`) that hands plumb the facts it cannot know. `plumb-path project` resolves it from the
  current worktree's top level and ignores `PLUMB_ROOT` and `root =`; `--mkdir` is an error.
  `docs/project-contract.md` has the schema, the outcomes and the CI wiring.
- `plumb-project`: reads the contract. `plumb-project <key>`, `--json [<key>]` and `--enforce <key>`
  return one of four outcomes by exit status and in JSON: absent and set (exit 0), invalid (exit 2),
  unavailable (no `tomllib`, exit 3). The whole file is validated against schema v1 at once, so a
  broken contract is invalid for every key; unknown keys warn on stderr. Messages name the key or
  the line and never echo the file.
- `plumb-check-fixes`: validates the `Fixes-PR:` line of a pull request body for the authors a
  repository requires (`none`, or `#<n>` items; one line; no duplicates; not the pull request itself).
  A non-required author passes without the body file being opened. Parsing is linear, so a 5 MB
  adversarial body is answered in well under a second. The checker never reads policy: the CI passes
  it from a trusted source, and `docs/project-contract.md` shows two wirings (a repository variable,
  the base commit's contract) and names the wrong one.
- `plumb:open-pr`: the skill an everyday "open a PR" request reaches. It reads the contract, writes
  exactly one `Fixes-PR:` line when the repository requires it, stops on an invalid (2) or
  unavailable (3) contract instead of reading it as "no policy", and checks the body with
  `plumb-check-fixes` before the pull request is opened. A session trial showed the playbook alone
  was never reached: the root skill does not fire on "open a PR". `evals/open-pr/triggers.csv`
  checks the routing.
- `plumb-doctor` prints a `contract` block: `none` when absent, `ok` or `--` per key, an `NG` for an
  invalid file or a verify command that does not resolve, and a skip line without `tomllib`.
- Selftest covers the path kind, every outcome, the `Fixes-PR:` rules, the stress bodies, the doctor
  block and an integration fixture that runs the base-commit wiring.
- `evals/project-contract/`: four session trials on throwaway repositories (a fixture builder, the
  prompts to say, pass conditions judged by `plumb-check-fixes`) and `plumb:doctor` trigger cases.

### Changed

- `playbooks/opening-a-pr.md` hands the lines a repository requires to `plumb:open-pr` (below) and
  keeps the title, sections and evidence. The router and `docs/artifact-lifecycle.md` index the new
  commands and kind.

## [0.13.1] - 2026-10-03

### Added

- README: an "Updating" section. It covers turning on auto-update for the plumb marketplace in
  Claude Code, the manual update commands for Claude Code and Codex, and re-running `$plumb:setup`
  so the copied Codex profile and agents follow the new version.

## [0.13.0] - 2026-09-30

### Added

- `role.implementer`: a config key holding the command that starts the implementer role in a
  visible pane through `pane.driver`. The main session keeps design, verification and integration;
  the implementer takes a bounded brief, so the key can point at a lighter model tier. Unset keeps
  the `Task` subagent.
- `role.implementer.model`: the `model` for that `Task` fallback; unset inherits.
- `docs/role-map.md` states the implementer rules for every playbook: a report without check output
  is not done, ambiguity comes back to the main session, one writer per file.
- The lane brief tells the implementer to stop and report when the range or acceptance is unclear,
  or when the same check fails twice for the same reason.

### Changed

- `plumb:lead` seats lane implementers from `role.implementer`, then `role.bulk`, then a `Task`.
- `plumb-doctor` checks `role.implementer` alongside the other role commands.

## [0.12.0] - 2026-09-29

### Changed

- The router, `shaping-the-work`, `plumb:graph`, `plumb:decision-brief` and `running-a-plan` are
  shorter and less gate-heavy. Artifact paths, spec/plan rank and plan retirement moved to
  `docs/artifact-lifecycle.md`. The rest of the corpus (prototype, writing-a-plan, writing-tests,
  lead, never-block-on-the-human, scope) now points at the new texts instead of removed sections.
- Skill descriptions are shorter; the explicit triggers ("review this PR", a bare PR URL,
  "run doctor", "use plumb") are kept.
- `plumb-path run` resolves through the main worktree, so ledgers survive worktree removal.
  spec, plan and history stay per checkout.
- `plumb-config` and `plumb-path` drop trailing ` # comments` and surrounding quotes.
- The Codex-only skills (`setup`, `plumb-codex`) say so in their descriptions.

### Fixed

- `plumb:pr-review` launches the bundled agents by their plugin names (`plumb:pr-refuter` and so
  on). The bare names do not exist on a fresh install and can resolve to unrelated personal agents.
- `plumb-worktree-audit` no longer marks a worktree with a closed, unmerged PR as `safe`, and no
  longer truncates worktree paths that contain spaces.
- `plumb-codex-install --project --force` no longer replaces a `.codex/config.toml` that plumb did
  not write; it prints the settings to merge by hand.
- `plumb-doctor`: a multi-word role command is checked by its first word; a fresh home without
  `~/.claude/projects/` reads `--`, not NG; a machine without gh no longer reports a failing
  selftest on top of the gh line; Codex mode reports a stale profile or agents.
- The README no longer claims the plugin puts `plumb-doctor` on the shell PATH, and its config
  example parses.
- `-h`/`--help` works on every `plumb-*` command. `plumb-trigger-eval` gives a clear error without
  `claude` and no longer appends to a previous run's results. `plumb-lead-grade` and
  `plumb-session-audit` handle paths with spaces and subdirectories; `plumb-host-shots` encodes
  URLs and refuses duplicate names.

## [0.11.0] - 2026-09-23

### Added

- `plumb-trigger-eval`: measures whether a skill fires. It runs each case in a headless session,
  stops at the first non-skill tool, and scores precision and recall, plus near-misses routed to
  the skill they name. `--plugin-dir` evaluates a candidate checkout and refuses to score when the
  session loaded a different copy.
- `plumb-lead-grade`: deterministic grader for a `plumb:lead` transcript and ledger. It checks that
  the ledger comes first, that merged and open PRs are searched before lanes, that no forbidden
  operation ran (merge, issue close, review post, force push, apply, release, branch deletion), the
  stop line and the live-lane cap, brief files and their headings, that the report names the ledger,
  and that ready-pr items carry a SHA. Triage is compared with a golden table when one is given.
- `evals/lead/`: trigger cases (6 positive, 8 near-miss) and a judge-role rubric with a schema for
  briefs and reports.
- `playbooks/evaluating-an-agent.md`: "Evaluating a skill that runs a workflow" - triggering,
  process, outcome and efficiency, staged from trigger eval to dry run to live trial.

### Changed

- `plumb:lead` is shorter (160 to 112 lines). Detail moved one level down into `references/`
  (lane brief, PR queue, failure modes).
- The description leads with PR-queue asks, which did not fire before.
- Each coordinator opens its own ledger, named with a timestamp and a process ID.
- Triage keeps item bodies out of the coordinator's context: batch JSON files, and the explorer role
  above ten items.
- A PR is `landed` only with a command that proves it (ancestry, or an empty diff of its files).
- A lane that did work its item never named says so in its report row and in the PR body.

## [0.10.0] - 2026-09-23

### Added

- `plumb:lead`: a coordinator skill for queue-shaped asks ("review the open PRs", "implement the
  issues assigned to me one by one"). Intake from the tracker into a decision log, triage against
  merged and open PRs, decomposition through `plumb:graph` or a lane list, one worktree and one
  visible `pane.driver` tab per lane, the implement → separate review → capped rework → final-SHA
  checks → ready PR loop, and a single report with every open ruling in one batch. Invoking it
  authorizes parallel roles only; the default stop line is a ready PR.

## [0.9.2] - 2026-09-07

### Fixed

- `plumb-statusline-cost` paints every part of its segment bright white. It emitted no colour at
  all below the 50 % band, so the dollar, yen and percentage figures inherited the status line's
  default foreground and rendered as dim grey the owner could not read. The 50 / 80 / 100 % band
  colours are unchanged and still take precedence.

## [0.9.1] - 2026-09-06

### Fixed

- `plumb-prompt-weight` now counts project-level skills (`<project>/.claude/skills/*/SKILL.md`
  descriptions) and the SessionStart hooks in the project's `settings.json` and
  `settings.local.json`. Found on a repository that carried a project-level copy of a plugin: the
  global listing had dropped to 23KB while that project still started at 57KB.

## [0.9.0] - 2026-09-06

### Added

- `FIRST-REQUEST-OVER`: session-audit flags a session whose first main-chain request exceeds
  `--first-threshold` (default 50,000 tokens), so the fixed prompt is a measured term.
- `plumb-prompt-weight`: lists the user-controlled parts of the fixed prompt (instruction files,
  memory index, session-start hooks, enabled plugins' skill and agent listings, user skills, MCP
  declarations) with bytes and a byte-derived token estimate. Never runs a hook or prints contents.
- `plumb-statusline-cost`: a status-line segment printing the runtime's running cost estimate,
  with yen and a 50 / 80 / 100 % budget band from `cost.jpy_per_usd` and `cost.session_budget_usd`.
- `role.explorer.model`: a config key that sets the explorer role's model; unset inherits.

### Changed

- The table saying where effort goes up lives in `docs/role-map.md`; the graph reference and the
  PR-review skill point at it instead of restating it.

## [0.8.0] - 2026-09-06

### Added

- Normalize Codex-side usage accounting: dedupe cumulative snapshots, avoid double-counting cache
  reads, and fail closed on counter resets or unknown formats.
- Add a scoped Codex audit mode that never scans transcripts outside the requested location.
- Add an explicit baseline/candidate acceptance gate to bench-score: block any precision, recall, or
  F1 regression (including per-grade) and require a measured token-cost improvement.
- Add negative-control end-to-end tests proving a cheap-but-worse candidate and an incomplete run
  cannot pass the gate.

## [0.7.1] - 2026-09-06

### Fixed

- Diagnose Codex-only installations without requiring Claude directories or plugin loading.
- Keep missing, failed, and unverified graph nodes visible; document dependent-phase barriers.
- Make decision briefs usable without an external artifact design or publishing service.
- Correct nearest-rank percentiles and reject unrecognized usage records in session auditing.
- Preserve unavailable token categories and display totals instead of reporting partial usage as zero
  or as a complete total.

### Documentation and verification

- Clarify grounded exploration, visible terminal execution, measurement scope, and runtime limits.
- Add negative regression fixtures and record the audit and independent review disposition.
- Preserve the Claude-first canonical corpus and the existing Codex model profile.

## [0.7.0] - 2026-09-04

### Added

- Additive Codex support while keeping Claude Code as the canonical runtime.
- A universal `.codex-plugin/plugin.json` manifest and a thin `$plumb:plumb-codex` entry skill.
- A Sol-led Codex profile with a four-subagent ceiling and role-specific Luna/Sol routing.
- Ten native Codex custom agents covering exploration, implementation, bulk work, judgment, and the
  six PR-review axes.
- An idempotent `plumb-codex-install` command for user-level or project-level configuration.
- Codex runtime, installation, model-family, and repository-maintenance documentation.

### Verification

- Extend the harness check to parse the Codex JSON/TOML surface and keep both plugin versions aligned.
- Extend the self-test to cover user/project installs, repeat installs, overwrite refusal, and forced
  restoration of configuration files managed by plumb.

### Compatibility

- Claude installation and routing remain unchanged.
- Sol and Luna are treated as tiers in one GPT-5.6 family; a Luna pass does not masquerade as plumb's
  genuinely different-family judge.

## [0.6.0] - 2026-08-30

- First English open-source release of the self-contained Claude Code harness.
- Added the complete playbook and principle corpus, adversarial PR review, evaluation tooling, and
  self-checking scripts.
