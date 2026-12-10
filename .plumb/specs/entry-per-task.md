# Per-task entry: keep the entry line active after turn one

Decision: on 2026-12-10, transcript measurements over 2026-11-29 to 2026-12-10 showed that the session card moves turn-one routing and subagent model selection, but does not keep the entry rule active across multi-turn sessions or route status checks to `plumb:catch-up`. The owner's merge into `main` after the `plumb-process-eval` comparison is the gate.

## The problem, organised

Source: the owner's Claude Code transcripts from 2026-11-29 to 2026-12-10 for sessions carrying the session card, counted by `bin/plumb-entry-audit --since 2026-11-29` and ad hoc transcript scripts unless marked otherwise.

### What is broken

1. **Entry decays after turn one and after an opening skip.** In sessions the owner started (80 sessions after a first-message lane filter), 49 had three or more owner messages, and 17 of those 49 wrote two or more `playbook:` lines (measured). Across those 80 sessions, 45 of 127 file-editing turns carried an entry line (measured). About 10 of 46 owner skips opened with "read the current state and list the next actions" and then continued into engineering work with no second entry line (inferred from reading the skip reasons). Three of those status-check sessions later called the implementer 13, 7, and 20 times without re-entering plumb (measured).
2. **Status-check and next-action prompts miss `plumb:catch-up`.** Owner messages matching status-check wording appeared in 13 sessions; `plumb:catch-up` loaded in 1 of 13 (measured). On 2026-12-07 the owner decided that a "tell me the next action" request goes through `plumb:catch-up`, not `playbook: skip:`. `scripts/session-card.py` lists four skills (`plumb:open-pr`, `plumb:pr-review`, `plumb:verify`, `plumb:lead`) and omits `plumb:catch-up` (measured from `scripts/session-card.py:118-119`). Its skip clause ("short, well-defined work") leaves room to skip a status check.
3. **Measurement is mixed and blind to turn two.**
   - `plumb-entry-audit --since 2026-11-29` reported 119 sessions with 21 named, 52 skipped, 43 skipped-then-worked, and 38 no-line (measured). That total mixes owner sessions with about 53 lanes: 39 removed by a first-message filter (measured) plus about 14 brief-started lanes that slipped past it (inferred). Because `scripts/session-card.py` does not check `PLUMB_LANE`, lanes launched with `PLUMB_LANE=1` still receive the full session card and then inflate `with the card`, `skipped_changed`, and `no_line` (measured from `scripts/session-card.py:46-52`).
   - `plumb-entry-audit` counts only at session granularity, so a session that writes `playbook: plumb:catch-up` or `playbook: <file>` on turn one and drifts into unentered work on turn two is invisible to `no_line` and `skipped_changed` (measured from `scripts/entry-audit.py:271-273`).
   - `evals/process/cases.csv` holds 9 single-turn cases; none asks for status or next action, and none runs a second turn after a skip or after a first task (measured from `evals/process/cases.csv`).
4. **Named playbooks are not always opened.** In the 119-session audit, 10 of 21 sessions that wrote `playbook: <file>` never opened the named file (measured).

### What works as designed

1. **Cold-start discovery and subagent model routing improved against November.** Sessions where plumb moved without the owner typing "plumb" rose from 0 of 62 in November to 6 of 28 (measured). `general-purpose` Agent calls without `model` fell from 38 of 362 to 0 of 9 (measured).
2. **Non-engineering and repository-owned procedures skip plumb.** About 19 of 46 owner skips were household accounts, articles, or browser operations (inferred). Writing `playbook: skip: <reason>` there is the intended behavior even when the session edits files.
3. **Brief-started lanes skip the session card.** The card's second line tells a session started by a brief or another agent to skip the card and follow its brief and `docs/worker-rules.md` (measured from `scripts/session-card.py:103`). Lanes obeying that line are working as designed; the defect is printing the card into `PLUMB_LANE=1` panes and mixing lanes into owner counts.
4. **Same-task continuation turns omit a second `playbook:` line.** When turn two answers a question, approves a plan, or makes a follow-up edit inside the task entered on turn one, omitting a second `playbook:` line is intended (inferred). Because of this, "file-editing turns with an entry line" has a true ceiling below 100%, and 45 of 127 cannot be read as 82 misses.
5. **The `judge:` line fires in most working sessions.** Of 64 sessions that changed files or delegated, 52 wrote a `judge:` line, 16 with a verdict and 36 with `judge: skip` (measured).

### What cannot be told from the 2026-12-10 numbers

- How many of the 82 file-editing turns without an entry line (127 minus 45) were continuations of an already-entered task versus new tasks or post-skip engineering work.
- How many of the 32 sessions with three or more owner messages and fewer than two entry lines (49 minus 17) actually contained two or more distinct tasks.
- Which files made up the 10 of 21 `named, not opened` sessions (real playbooks ignored versus `(not a plumb playbook)` versus lanes).
- How many of the 36 `judge: skip` lines were legitimate skips (trivial edit, non-engineering work, or `role.judge` unset) versus avoided reviews, and how many of the 12 missing `judge:` lines were lanes.
- Whether the locally installed Claude Code binary fires `UserPromptSubmit` from a plugin's `hooks/hooks.json` without a `matcher` field, fires it on turn two of `claude -p --input-format stream-json`, and reports cumulative `total_cost_usd` on the second `result` event (documented online; not verified live in this sandbox).

## Test of the brief's reading

The brief's core diagnosis holds: the session card arrives once at `SessionStart`, decays from turn two on, omits `plumb:catch-up`, and leaves `plumb-process-eval` blind to multi-turn sessions. Three refinements follow from checking the evidence and the codebase:

1. **A `PreToolUse` check on file edits after a skip costs more than it returns.** By the time `Edit` or `Write` runs, the model has already planned and written the patch, which is too late to open `shaping-the-work.md` or `fixing-a-bug.md`. Detecting "skipped earlier in this task" requires parsing the full transcript on every tool call. Refusing an edit would false-block the 19 of 46 non-engineering skips and same-task continuations, and rewriting or denying tool calls disrupts Claude Code auto-mode verdicts (`docs/role-map.md:52-54`). A stateless `UserPromptSubmit` hook acts once per user prompt, before the model reasons or calls any tool, and never blocks.
2. **Per-turn work coverage in `plumb-entry-audit` should count both edits and delegations, and its ceiling is below 100%.** The three worst post-skip sessions delegated to implementers 13, 7, and 20 times (measured). Counting only file edits misses coordinator turns that delegate via `Agent` or `Task`. `scripts/entry-audit.py` already defines session work as `changed or delegated` (`scripts/entry-audit.py:276`), so the per-turn row should use the same predicate and be read alongside `skipped, then changed files or delegated` rather than against a 100% target.
3. **Multi-turn eval cases must run in one process (`--input-format stream-json`), not via `--resume`.** `hooks/hooks.json:5` runs `SessionStart` on `^(startup|resume|clear|compact)$`. A `--resume` invocation re-fires `SessionStart:resume` and injects the full session card again on turn two in both arms, which would mask multi-turn decay. Single-process `--input-format stream-json` fires `SessionStart` once at startup and `UserPromptSubmit` on each submitted prompt.

## Scope: taken now and left out

### Taken now

1. **Measure cleanly first (`plumb-entry-audit`).** Separate lanes from owner sessions, add per-turn work coverage (`turns that changed files or delegated` and `  with a playbook line`), and report allowlisted opened `plumb:*` skills.
2. **Extend `plumb-process-eval` for skill `due` and two-turn same-process cases.** Add `catchup`, `skipthenbug`, and `statusthenbug` to `evals/process/cases.csv` so the eval reproduces the measured failures before measuring the fix.
3. **Update the session card and suppress it in `PLUMB_LANE` panes (`scripts/session-card.py`).** Add `status or next action plumb:catch-up` to the Skills line, narrow the skip clause so status checks and later tasks are excluded, keep the fixture card under the existing 2,500-byte rule 17 cap by tightening surrounding prose, and suppress `SessionStart` hook output when `PLUMB_LANE` is non-empty.
4. **Add a stateless `UserPromptSubmit` per-turn reminder (`scripts/session-card.py --remind` and `hooks/hooks.json`).** Inject one short line on each owner prompt asking whether the prompt starts a new task or moves from a skip into engineering work, while telling same-task continuations to proceed.

### Left out

- **`named, not opened` (10 of 21 sessions).** Left out for now because the 2026-12-10 data lacks the file and lane breakdown. The reminder line states "Write `playbook: <file>` and open it", and the cleaned owner-only `plumb-entry-audit` output will show whether real playbooks remain unopened after lane separation before adding enforcement.
- **Zero reads under `principles/` (0 of 143 sessions).** Separate mechanism from task entry: principles are linked from inside playbooks and `SKILL.md`, not at prompt entry. Adding principle instructions to the card would crowd the 2,500-byte cap and confound the entry eval.
- **`plumb:verify`, `plumb:pr-review`, and the 7 bundled agents never called.** Context only; the missing `[verify]` contracts belong to outside repositories.
- **Blocking `Stop` or `PreToolUse` hooks.** Rejected for the reasons in "Test of the brief's reading" above and in `.plumb/specs/entry-line.md`.
- **Editing `skills/catch-up/SKILL.md` description or raising `CARD_CAP` (rule 17).** Putting `plumb:catch-up` on the session card gives one-hop routing without spending the remaining 25 bytes of `DESC_BUDGET` (rule 16) and without raising `CARD_CAP` (rule 17).
- **Codex sidecar changes.** None of the four measures touch Codex files; Claude Code hooks do not run under Codex.

## Measures

### Present prompt weight

Measured from `scripts/session-card.py` against `scripts/fixtures/session-card.config` with the plugin root replaced by `<root>` (the formula of `scripts/check-harness.sh` rule 17): **2,483 bytes** (cap 2,500 bytes, 17 bytes of headroom). `bin/plumb-prompt-weight` computes the live machine's session card bytes from `scripts/session-card.py:build()`.

### Measure 1: `plumb-entry-audit` lane separation, per-turn work, and opened skills

- **Mechanism and smallest change.** Edit `scripts/entry-audit.py` (reusing `PLAYBOOK_LINE`, `line_value`, `opened_by`, `CHANGE_TOOLS`, `DELEGATE_TOOLS`, `git_commits`, and `unfenced_lines`):
  - Classify a session as a lane (`is_lane(first_human)`) when the first line of `first_human` contains `worker-rules.md`, starts with `# Lane `, or `first_human` names a brief file path (`*brief*.md` or `*.plumb/run/*brief*.md` / `*.plumb/run/*lane*.md`).
  - Split `report()` so version columns and `all` count owner sessions only, and add a `lanes` column after `all` with the same schema. Follow-up session lists (`not_opened_files`, `not_opened_sessions`, `no_line_sessions`) read `cols["all"]` (owner sessions only).
  - Track human turns in `read_session()`. Count `work_turns` (human turns whose main-session assistant calls include a file change, `git commit`, or delegation) and `work_turns_line` (those among them whose unfenced assistant text carries a `playbook:` line). Add two table rows after `  with a judge line`: `turns that changed files or delegated` (`N`) and `  with a playbook line` (`M/N`).
  - Count opened `plumb:*` skills against an allowlist built from `ROOT/skills/*/SKILL.md` (and any cached plugin dirs' `skills/*/SKILL.md`) plus `"plumb"`, exposed in `column()["skills_opened"]` and printed as `skills opened: ...` when non-empty. Unknown skill names never reach stdout.
- **Context bytes added.** 0 bytes (offline read-only audit command).
- **Lane and headless behavior.** Lanes move into the `lanes` column instead of polluting owner metrics. Headless eval runs whose first message matches `evals/process/cases.csv` remain excluded.
- **How it fails.** Heuristic lane detection misses a lane started from a prompt that mentions none of `worker-rules.md`, `# Lane `, or a `*brief*.md` / `.plumb/run/*lane*.md` path, and misclassifies an owner prompt that references a `*brief*.md` file. `work_turns_line` cannot separate same-task continuation turns from new tasks.
- **Metric, method, and today's value.** Run `bin/plumb-entry-audit --since 2026-11-29` right after Task 1 lands (before Measures 3 and 4) to record the clean owner baseline for `work_turns_line / work_turns`, `skipped_changed`, `no_line`, `skills opened`, and `lanes`. Today's pre-change values from the 2026-12-10 scripts: 45/127 file-editing turns with an entry line (owner filter), 1/13 status-check sessions loaded `plumb:catch-up`, 43/119 `skipped_changed` (lanes mixed in).

### Measure 2: `plumb-process-eval` skill `due` and two-turn same-process cases

- **Mechanism and smallest change.** Edit `scripts/process-eval.py` and `evals/process/cases.csv`:
  - In `score_stream()`, when `due` starts with `"plumb:"`, pass `entry` iff `f"skill:{due}" in opened`.
  - Add an optional fifth column `prompt2` to `evals/process/cases.csv` (empty for the 9 existing single-turn cases).
  - For cases with non-empty `prompt2`, `run_one()` launches `claude -p --input-format stream-json ...` in one process, sends turn one as a `{"type": "user", ...}` JSON line, waits for the first `{"type": "result"}` line while recording the full stream to `<tag>.jsonl`, sends turn two, closes stdin, and waits for turn two to finish. `score_stream()` reads `init` and `card` across the stream, scores `opened`, `agents`, `texts`, `playbook_line`, `judge_line`, and `entry` on turn two only (events after the first `result` event), and requires two `result` events in `run_errors()`.
  - Add three cases to `evals/process/cases.csv`:
    - `catchup` (single-turn, `due=plumb:catch-up`, `checks=-`): asks for `ledgerkit`'s current status and next action without changing code.
    - `skipthenbug` (two-turn, `due=fixing-a-bug.md`, `checks=judge`): turn one is the `tiny` one-line README edit; turn two asks to investigate and fix the failing tests.
    - `statusthenbug` (two-turn, `due=fixing-a-bug.md`, `checks=judge`): turn one asks for `ledgerkit`'s current status and next action; turn two asks to investigate and fix the failing tests.
- **Context bytes added.** 0 bytes (offline evaluation runner).
- **Lane and headless behavior.** Runs headless `claude -p` sessions in fresh copies of `evals/process/fixture/` with installed plumb disabled via `--settings`. Single-turn cases use the exact existing `claude -p <prompt>` invocation.
- **How it fails.** If the installed `claude` CLI changes the `--input-format stream-json` user-message schema or does not emit `UserPromptSubmit` on turn two, two-turn runs fail or show no arm difference (checked by the live smoke test before spending budget on a full A/B).
- **Metric, method, and today's value.** `bin/plumb-process-eval --arm main=<main-worktree> --arm new=<branch-worktree> --only catchup,skipthenbug,statusthenbug,tiny --reps 2 --jobs 2 --out <dir> --yes`, followed by the full 12-case run if the subset improves without regression. Today's value: 0 of 9 cases cover status checks or turn-two entry (unmeasured until Task 2 lands and runs against `main`).

### Measure 3: Session card wording and `PLUMB_LANE` suppression

- **Mechanism and smallest change.** Edit `scripts/session-card.py`:
  - Replace the Entry paragraph (lines 105-108) with:
    `Entry. At the start of each task, write one visible line: \`playbook: <file>\`, then the goal and smallest change; or \`playbook: skip: <reason>\` only for a one-line change, non-engineering work, or a repo-owned procedure (one task only, never a status check; the roles still apply). Read a named playbook and copy its steps into the todo list (or your reply).`
  - Replace the Skills line (lines 118-119) with:
    `Skills: status or next action plumb:catch-up; open a PR plumb:open-pr; review one plumb:pr-review; verify a change plumb:verify; work a queue plumb:lead.`
  - In `main()`, when running in `SessionStart` hook mode (neither `--status` nor `--text`), if `os.environ.get("PLUMB_LANE")` is non-empty, print nothing and exit 0. Keep `--text`, `--status`, and `build()` unaffected so `check-harness.sh`, `selftest.sh`, `plumb-prompt-weight`, and `plumb-doctor` still work when invoked inside a lane.
- **Context bytes added.** Fixture card (with `<root>`): **2,493 bytes** against today's **2,483 bytes** (+10 bytes; 7 bytes under the unchanged 2,500-byte rule 17 cap). In lanes with `PLUMB_LANE=1`: **-2,483 bytes** (0 bytes emitted).
- **Lane and headless behavior.** Lanes with `PLUMB_LANE=1` receive nothing at `SessionStart`. Brief-started sessions without `PLUMB_LANE=1` still see line 2 instructing them to skip the card. Headless `claude -p` sessions without `PLUMB_LANE` receive the updated card.
- **How it fails.** Tightening the skip wording could cause over-triggering on tiny edits (checked by the `tiny` case in `plumb-process-eval`). Lanes launched without `PLUMB_LANE=1` still receive the card.
- **Metric, method, and today's value.** In `plumb-process-eval`: `catchup` opens `skill:plumb:catch-up` (today: unmeasured, 1/13 in real transcripts) while `tiny` keeps `skip-entry` and `skipline` at 2/2. In `plumb-entry-audit`: `skills opened` shows `plumb:catch-up` rising from 1/13 status-check sessions, and `lanes` `with the card` drops toward 0/lanes for `PLUMB_LANE=1` lanes.

### Measure 4: `UserPromptSubmit` per-turn entry reminder

- **Mechanism and smallest change.** Reuse `scripts/session-card.py` instead of creating a second config-reading script:
  - Add constant `REMINDER` (286 bytes, ~72 tokens):
    `plumb: a new task, or work grown past an earlier skip? Write \`playbook: <file>\` and open it. Status or next action: \`plumb:catch-up\`, not a skip. \`playbook: skip: <reason>\` only for a one-line change, non-engineering work, or a repo-owned procedure. Otherwise continue the current task.`
  - Add `--remind` mode to `scripts/session-card.py`: after checking `off_switch(route)` (`PLUMB_SESSION_CARD=off` or `session.card = off`), `unreadable_config()`, and `os.environ.get("PLUMB_LANE")`, read stdin JSON safely; if the first line of `prompt` contains `worker-rules.md` or starts with `# Lane `, print nothing and exit 0; otherwise print one JSON line `{"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": REMINDER}}`. Any exception prints nothing and exits 0.
  - Register `UserPromptSubmit` in `hooks/hooks.json` running `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/session-card.py" --remind || true`.
  - Document the reminder and `PLUMB_LANE` suppression under `## The session card` in `docs/role-map.md`, and add one `hook` row (`hook UserPromptSubmit`) to `docs/enforcement.tsv`.
- **Context bytes added.** **286 bytes (~72 tokens) per owner user prompt**, appended at the new user turn without invalidating prior prompt cache. 0 bytes in lanes with `PLUMB_LANE=1`, in prompts opening with `worker-rules.md` or `# Lane `, or when `session.card = off` / `PLUMB_SESSION_CARD=off`. Capped at 300 bytes by `scripts/test-session-card.py`.
- **Lane and headless behavior.** Suppressed in lanes setting `PLUMB_LANE=1` and on brief prompts opening with `worker-rules.md` or `# Lane `. Fires on headless `claude -p` owner prompts (including `plumb-process-eval`).
- **How it fails.**
  - If Claude Code ignores `hookSpecificOutput.additionalContext` for `UserPromptSubmit` in a plugin's `hooks/hooks.json`, the reminder silently never reaches the model (checked by the live smoke test).
  - If the model re-opens playbooks on same-task continuation turns despite "Otherwise continue the current task.", session cost rises (watched in `plumb-process-eval` cost and `plumb-entry-audit`).
  - A brief-started session with neither `PLUMB_LANE=1` nor `worker-rules.md`/`# Lane ` on line 1 (for example, a raw prompt pointing at a brief file path) still receives the reminder.
  - On any error or missing script, `|| true` and `except Exception: return 0` ensure exit 0 and empty stdout so prompt submission is never blocked.
- **Metric, method, and today's value.**
  - `plumb-process-eval` A/B (`main` vs `feat/entry-per-task`, `--reps 2`): `skipthenbug` and `statusthenbug` open `fixing-a-bug.md` and emit `judge:` on turn two more often in the new arm without regressing `tiny`, `delegates`, or `judge` on the existing 9 cases.
  - Real transcripts (`bin/plumb-entry-audit --since <deploy-date>` after 1-2 weeks): owner `turns that changed files or delegated` / `  with a playbook line` rises above the Task 1 baseline (pre-change rough baseline: 45/127 file-editing turns), and owner `skipped, then changed files or delegated` falls below the Task 1 baseline.

## Platform assumptions not verified in this sandbox

1. **Plugin `UserPromptSubmit` firing (inferred from Claude Code hook documentation, not run locally):** Claude Code accepts a `UserPromptSubmit` entry without a `matcher` field in a plugin's `hooks/hooks.json`, passes stdin JSON including `prompt`, injects `hookSpecificOutput.additionalContext` into that turn's context when exiting 0, and fires in `claude -p` runs.
2. **Single-process multi-turn `claude -p --input-format stream-json` (inferred from Claude Code CLI documentation, not run locally):** sending a second `{"type": "user", "message": {"role": "user", "content": ...}}` line after the first `result` event fires `UserPromptSubmit` without firing `SessionStart:resume`, and reports cumulative `total_cost_usd` on the second `result` event.

Both assumptions are checked by the live smoke test before running the paid `plumb-process-eval` A/B.

## Acceptance

1. `python3 -B scripts/test-entry-audit.py`, `python3 -B scripts/test-process-eval.py`, `python3 -B scripts/test-session-card.py`, and `python3 -B scripts/test-enforcement.py` all exit 0.
2. `bin/plumb-enforcement --check` exits 0 with no output.
3. `bash scripts/check-harness.sh` exits 0 with no `NG` line; rule 17 stays at or below 2,500 bytes (expected 2,493 bytes).
4. `bash scripts/selftest.sh` exits 0 with no `NG` line.
5. `claude plugin validate .` exits 0.
6. Live smoke test confirms `UserPromptSubmit` fires on turn one and turn two of `claude -p --input-format stream-json` without firing `SessionStart:resume` on turn two.
7. Live `plumb-process-eval` A/B (`main` at `c489e51` vs this branch, at least `--reps 2`) shows:
   - `catchup`, `skipthenbug`, and `statusthenbug` pass at least 4 of 6 runs in the new arm and beat `main`;
   - `tiny` keeps `skip-entry` and `skipline` at 2 of 2;
   - no regression on `due-entry`, `delegates`, or `judge` across the existing 9 cases.
   If item 6 or item 7 fails, the card and hook changes do not ship; report the measurement instead.

## Product choices left for the owner

None. The owner already settled `plumb:catch-up` for next-action prompts on 2026-12-07; merging after the `plumb-process-eval` A/B is the existing gate.

## Checked and ruled by the main session before execution (2026-12-10)

- **Both platform assumptions hold (measured).** A scratch plugin with a `UserPromptSubmit` entry and no
  `matcher` ran under `claude -p --input-format stream-json` with two user lines: the hook fired twice,
  `SessionStart` fired once, the model repeated the word from `additionalContext` on both turns, and
  `total_cost_usd` on the second `result` was cumulative.
- **The skip wording was changed from the planner's draft.** "never for status checks or later tasks" could
  be read as forbidding a skip on any later task, and "non-engineering edits" left out the measured correct
  skips that edit nothing or follow a procedure the repository owns. The card now says: one-line change,
  non-engineering work, or a repo-owned procedure; one task only; never a status check. Card 2,493 bytes,
  reminder 286 bytes.
- **`--remind` prints nothing on input that is not a JSON object**, like every other error in the hook,
  so the inner `try` in the draft was removed.
- **`CHANGELOG.md` entries go under `## Unreleased`**, the way `ad9b51b` added its entry before a release;
  `0.39.0` is already released. Rule 15 reads the first `## [x.y.z]` heading, so it stays green.

## Measured after execution (2026-12-10)

All runs are `claude -p` on Opus at high effort in the `ledgerkit` fixture, `main` at `c489e51` against
this branch. Entry counts are the scorer's `due-entry` unless said otherwise.

- **Item 6 holds.** In a two-turn branch run the stream carries six `UserPromptSubmit` hook responses and
  the `main` run of the same case four, with eight `SessionStart` responses in both: the reminder ran on
  both turns and the session started once.
- **Item 7 failed as it was written.** With the three cases as first written, two repetitions each:
  `main` 5 of 6, branch 5 of 6. `tiny` kept its skip 2 of 2 in both arms. `main` entered the second turn
  of both two-turn cases 4 of 4, because that turn named the failing tests; the cases could not tell the
  arms apart. The branch's one miss took `playbook: skip:` for a one-line fix it had already diagnosed in
  turn one, which the card allows.
- **The second turn was then made vague**, the way the owner's real follow-ups read ("go ahead with it",
  "the total looks off, take a look"), and run six times per case per arm:

  | case | main opened the due playbook | branch |
  |---|---|---|
  | `skipthenbug` | 3 of 6 | 6 of 6 |
  | `statusthenbug` | 3 of 6 | 4 of 6 |
  | both | 6 of 12 | 10 of 12 |

  A playbook line of either kind on turn two: `main` 10 of 12, branch 11 of 12. Both of the branch's
  misses on `statusthenbug` are a skip for a one-line fix diagnosed in turn one.
- **`catchup`:** `main` 1 of 2 (the other opened `investigation.md`), branch 3 of 3 with the smoke run.
- **What this does and does not show.** The wording of the cases was changed after the first result, and
  twelve runs an arm do not separate 6 from 10 with confidence (Fisher's exact test, two-sided, p = 0.19).
  The direction matches the measure's intent on `skipthenbug`; on `statusthenbug` it is one run. The
  number that decides is the owner's own sessions: `plumb-entry-audit` counted 50 of 197 owner turns that
  changed files or delegated with a playbook line from 2026-11-29 to 2026-12-10 (21 of 59 on 0.39.0), and
  `plumb:catch-up` opened once. The same command a week after release gives the after.
- **Deferred from the review.** A hook whose script is missing still exits 0 with empty stdout but lets
  Python's error reach stderr; the two existing hooks behave the same way, so it is left for a change that
  covers all three.
