# Plan: per-task entry line and multi-turn measurement

> **This plan is disposable and goes stale the moment execution starts.** The source of truth is `.plumb/specs/entry-per-task.md`. Retire this file under `.plumb/history/` once execution finishes (`docs/artifact-lifecycle.md`).

**What is being built:** Per-task entry enforcement and measurement for plumb: clean owner-vs-lane and per-turn work auditing in `plumb-entry-audit`, skill and two-turn same-process evaluation in `plumb-process-eval`, a tightened session card with `plumb:catch-up` and `PLUMB_LANE` suppression, and a stateless `UserPromptSubmit` per-turn reminder hook.

**How it is being built:** Four sequential tasks on branch `feat/entry-per-task` (cut from `main` at `c489e51`, plumb `0.39.0`). Measurement lands first (Tasks 1 and 2) so the main session captures today's real-transcript baseline and has multi-turn eval coverage before changing session behavior (Tasks 3 and 4). Every change reuses existing scripts and helpers rather than adding parallel scripts.

**Spec:** `.plumb/specs/entry-per-task.md`

**Handoff:** Hand out each task independently to an implementer role (`opencode run` with DeepSeek v4.1 flash, one task per run). Each implementer reads only its own task section and edits only the files named in that task; it does not commit, push, or open a pull request. After each task, the main session reviews the diff, runs the task's gate command, captures any required baseline, and commits on `feat/entry-per-task`.

## Global constraints (copied verbatim from the spec and repository rules)

- **Working directory:** `<repo>/.claude/worktrees/entry-per-task` (branch `feat/entry-per-task`, base `c489e51`, version `0.39.0`).
- **Standard library only:** Python standard library only; shell as existing scripts write it. No third-party packages.
- **No version bump and no release:** keep `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, and the first `## [x.y.z]` heading of `CHANGELOG.md` at `0.39.0`; new entries go under `## Unreleased` above it (required by `scripts/check-harness.sh` rule 15).
- **No Codex sidecar edits:** none of the four tasks touch `.codex-plugin/` or `.codex/`.
- **Session card byte cap (rule 17):** `scripts/session-card.py --text` on `scripts/fixtures/session-card.config` with the plugin root replaced by `<root>` must stay at or below 2,500 bytes (target: 2,493 bytes).
- **Per-turn reminder cap:** `REMINDER` in `scripts/session-card.py` must stay at or below 300 UTF-8 bytes (exact string: 273 bytes).
- **Hook safety:** every hook command in `hooks/hooks.json` appends `|| true` and every hook script catches exceptions, prints nothing on error, and exits 0 so a session or prompt is never blocked.
- **Enforcement table:** every new hook in `hooks/hooks.json` gets one tab-separated row in `docs/enforcement.tsv`, validated by `bin/plumb-enforcement --check`.
- **Code quality (hard requirement checked at every gate):**
  - No comment that restates the code, narrates the change, or records history. Keep a comment only when it states a constraint the code cannot express. Match the comment density of the edited file.
  - No commented-out code.
  - No variable that only renames an expression used once. No function with one caller that adds no name worth having. No unused parameter, import, option, or flag. Nothing added for a future need.
  - No second copy of a helper the repository already has.
  - Smallest change that meets the measure. Remove before adding.

## File map

No new files are created. Twelve existing files are edited:

| File | Responsibility in this plan | Task |
|---|---|---|
| `scripts/entry-audit.py` | Separate lanes from owner sessions, count per-turn work and entry lines, count allowlisted opened `plumb:*` skills | 1 |
| `scripts/test-entry-audit.py` | Regression tests for lane separation, per-turn work counts, opened skills allowlist, and no secret leaks | 1 |
| `scripts/process-eval.py` | Support `due = plumb:<skill>` and two-turn same-process sessions via `--input-format stream-json` | 2 |
| `evals/process/cases.csv` | Add optional `prompt2` column and cases `catchup`, `skipthenbug`, `statusthenbug` | 2 |
| `scripts/test-process-eval.py` | Regression tests for skill `due`, two-turn stream scoring, two-turn stub runner, and the 12-case corpus | 2 |
| `docs/evals.md` | Document skill `due`, optional `prompt2`, and the three new cases | 2 |
| `scripts/session-card.py` | Add `plumb:catch-up`, tighten Entry skip wording, suppress hook output under `PLUMB_LANE`, add `--remind` mode | 3, 4 |
| `scripts/test-session-card.py` | Regression tests for updated card wording, `PLUMB_LANE` suppression, `--remind` mode, and `hooks.json` wiring | 3, 4 |
| `hooks/hooks.json` | Wire `UserPromptSubmit` to `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/session-card.py" --remind \|\| true` | 4 |
| `docs/role-map.md` | Document `plumb:catch-up`, `PLUMB_LANE` suppression, and the `UserPromptSubmit` reminder under `## The session card` | 4 |
| `docs/enforcement.tsv` | Add one `hook` row (`hook UserPromptSubmit`) pointing at `docs/role-map.md#The session card` | 4 |
| `CHANGELOG.md` | Add an `## Unreleased` section above `## [0.39.0] - 2026-12-05` | 4 |

## Parallelism analysis

1. **What gate must pass before anything else starts:** `bash scripts/check-harness.sh` passes on clean `feat/entry-per-task` at `c489e51`.
2. **Which workstreams are independent:** Task 1 (`entry-audit.py`) and Task 3 (`session-card.py` wording) edit disjoint files, and Task 2 (`process-eval.py`) shares `evals/process/cases.csv` only as a read-only input to `entry-audit.py`. Tasks 3 and 4 both edit `scripts/session-card.py` and `scripts/test-session-card.py`, so Task 4 depends on Task 3.
3. **What mutable state they share:** All four tasks run sequentially in the same working tree (`<repo>/.claude/worktrees/entry-per-task`), and Tasks 3 and 4 mutate `scripts/session-card.py` and `scripts/test-session-card.py`.
4. **Smallest safe decomposition:** Execute Tasks 1 -> 2 -> 3 -> 4 sequentially in one working tree, committing after each gate. Task 1 lands first so the main session captures today's real-transcript baseline before any behavior changes.

## Pull request verification boxes

- **Unit:**
  - `python3 -B scripts/test-entry-audit.py`
  - `python3 -B scripts/test-process-eval.py`
  - `python3 -B scripts/test-session-card.py`
  - `python3 -B scripts/test-enforcement.py`
  - `bin/plumb-enforcement --check`
  - `bash scripts/check-harness.sh`
  - `bash scripts/selftest.sh`
- **Live:**
  1. `claude plugin validate .` (zero cost; verifies `hooks/hooks.json` accepts `UserPromptSubmit` without `matcher`).
  2. Real-transcript baseline after Task 1 (before Task 3): `bin/plumb-entry-audit --since 2026-11-29`.
  3. Live two-turn smoke test (main session, after Task 4, before full A/B) in a scratch copy of `evals/process/fixture/` using `claude -p --input-format stream-json --output-format stream-json --verbose --include-hook-events --plugin-dir <branch-worktree> --settings '{"enabledPlugins":{"plumb@plumb":false}}' --max-budget-usd 1`: send two user JSON lines (turn one `tiny`, turn two `bug`), confirm `UserPromptSubmit` hook event fires on both turns, confirm `SessionStart` fires once (no `resume` on turn two), and confirm whether `total_cost_usd` on the second `result` event is cumulative.
  4. `bin/plumb-process-eval --arm main=<main-worktree> --arm new=<branch-worktree> --only catchup,skipthenbug,statusthenbug,tiny --reps 2 --jobs 2 --out /tmp/pe-entry-1 --yes`, followed by the full 12-case run (`--reps 2`) if the subset beats `main` without regressing `tiny`.
- **Perf:**
  - Metric 1: `SessionStart` fixture card bytes with `<root>` (`scripts/check-harness.sh` rule 17). Baseline on `main` (`c489e51`): 2,483 bytes. Target: 2,493 bytes. Fails if > 2,500 bytes.
  - Metric 2: `UserPromptSubmit` per-turn reminder UTF-8 bytes (`scripts/test-session-card.py`). Baseline on `main`: 0 bytes. Target: 273 bytes. Fails if > 300 bytes.

---

## Task 1: Separate lanes, count per-turn work, and list opened skills in `plumb-entry-audit`

### Tree state when this task starts

Clean working tree on branch `feat/entry-per-task` at commit `c489e51` (plumb `0.39.0`).

### Files touched

- Test: `scripts/test-entry-audit.py` (lines 138-140, 165-204, 216-218, 245-271, and append new cases before line 307)
- Edit: `scripts/entry-audit.py` (lines 35-50, 163-175, 193-210, 232-279, 293-355)

### Surface received and handed on

- **Receives:** Existing `scripts/entry-audit.py` importing `PLAYBOOK_LINE`, `JUDGE_LINE`, `line_value`, `opened_by`, `load_cases` from `scripts/process-eval.py` via `runpy.run_path`.
- **Hands on:**
  - `is_lane(first_human: str) -> bool`
  - `read_session(path, since, until, eval_prompts) -> tuple[dict | None, str | None]` returning additional keys `"lane": bool`, `"work_turns": int`, `"work_turns_line": int`, `"skills_opened": list[str]`
  - `column(sessions: list[dict]) -> dict` returning additional keys `"work_turns": int`, `"work_turns_line": int`, `"skills_opened": dict[str, int]`
  - `report(sessions, excluded, since, until) -> dict` with `columns` ordered `[...owner versions, "all", "lanes"]` (version columns and `"all"` count owner sessions only; `"lanes"` counts lane sessions)
  - `ROWS` gaining `("work_turns", "turns that changed files or delegated")` and `("work_turns_line", "  with a playbook line")`

### Steps

#### Step 1: Write the failing tests in `scripts/test-entry-audit.py`

Apply these five edits to `scripts/test-entry-audit.py`:

**Edit 1a.** Find lines 138-140:
```python
LABELS = ("sessions in the period", "with the card", "named a playbook", "named and opened it", "named, not opened",
          "skipped, then changed files or delegated", "skipped", "no line", "changed files or delegated", "  with a judge line")
```
Replace with:
```python
LABELS = ("sessions in the period", "with the card", "named a playbook", "named and opened it", "named, not opened",
          "skipped, then changed files or delegated", "skipped", "no line", "changed files or delegated", "  with a judge line",
          "turns that changed files or delegated", "  with a playbook line")
```

**Edit 1b.** Find lines 164-202:
```python
# Versions: the card's first line wins; failing that the cache path the session opened; else unknown (last).
assert list(cols) == ["0.33.0", "0.34.0", "0.35.0", "unknown", "all"], list(cols)
want = {  # sessions, card, named, named_opened, named_not_opened, skipped, skipped_changed, no_line, changed, judge
    "0.33.0": (1, 0, 1, 1, 0, 0, 0, 0, 0, 0),
    "0.34.0": (1, 1, 0, 0, 0, 1, 0, 0, 0, 0),
    "0.35.0": (5, 5, 3, 1, 2, 1, 1, 1, 5, 2),
    "unknown": (6, 0, 2, 1, 1, 1, 0, 2, 2, 0),
    "all": (13, 6, 6, 3, 3, 3, 1, 3, 7, 2),
}
keys = ("sessions", "card", "named", "named_opened", "named_not_opened", "skipped", "skipped_changed", "no_line", "changed", "judge")
for name, nums in want.items():
    assert tuple(cols[name][k] for k in keys) == nums, (name, [cols[name][k] for k in keys])
# The sidechain's edit and playbook line are not the main session's: S8 is counted, with no line and no change.
assert "s8-sidechain-only" not in cols["all"]["no_line_sessions"]
# Named, not opened: file names and counts, and a name that is no plumb playbook is not printed.
assert cols["all"]["not_opened_files"] == {"(not a plumb playbook)": 1, "investigation.md": 1, "writing-tests.md": 1}, cols["all"]["not_opened_files"]
assert sorted(cols["all"]["not_opened_sessions"]) == ["s12-private-name", "s13-two-named", "s2-named-not-opened"]
assert cols["all"]["no_line_sessions"] == ["s4-no-line", "s14-changed-no-judge", "s15-judge-sidechain"], cols["all"]["no_line_sessions"]

# The table: one cell per column, n/sessions, and named-and-opened also over named.
t = table(out)
assert set(t) == set(LABELS), sorted(t)
assert t["sessions in the period"] == ["1", "1", "5", "6", "13"], t
assert t["with the card"] == ["0/1", "1/1", "5/5", "0/6", "6/13"], t
assert t["named a playbook"] == ["1/1", "0/1", "3/5", "2/6", "6/13"], t
assert t["named and opened it"] == ["1/1 (1/1 named)", "0/1 (0/0 named)", "1/5 (1/3 named)", "1/6 (1/2 named)", "3/13 (3/6 named)"], t
assert t["named, not opened"] == ["0/1", "0/1", "2/5", "1/6", "3/13"], t
assert t["skipped"] == ["0/1", "1/1", "1/5", "1/6", "3/13"], t
assert t["skipped, then changed files or delegated"] == ["0/1", "0/1", "1/5", "0/6", "1/13"], t
assert t["no line"] == ["0/1", "0/1", "1/5", "2/6", "3/13"], t
# The judge rows: sessions that changed files or delegated (over all sessions), then how many of those wrote a
# `judge:` line in the main session (over that count). A judge line in a sidechain, or in a session that changed
# nothing, is not counted; a prose mention of "judge" is not a line.
assert t["changed files or delegated"] == ["0/1", "0/1", "5/5", "2/6", "7/13"], t
assert t["  with a judge line"] == ["0/0", "0/0", "2/5", "0/2", "2/7"], t
assert cols["all"]["changed"] == 7 and cols["all"]["judge"] == 2, cols["all"]
header = out.splitlines()[2].split()
assert header == ["0.33.0", "0.34.0", "0.35.0", "unknown", "all"], header
```
Replace with:
```python
# Versions: the card's first line wins; failing that the cache path the session opened; else unknown (last).
assert list(cols) == ["0.33.0", "0.34.0", "0.35.0", "unknown", "all", "lanes"], list(cols)
want = {  # sessions, card, named, named_opened, named_not_opened, skipped, skipped_changed, no_line, changed, judge, work_turns, work_turns_line
    "0.33.0": (1, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0),
    "0.34.0": (1, 1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0),
    "0.35.0": (5, 5, 3, 1, 2, 1, 1, 1, 5, 2, 5, 4),
    "unknown": (6, 0, 2, 1, 1, 1, 0, 2, 2, 0, 2, 0),
    "all": (13, 6, 6, 3, 3, 3, 1, 3, 7, 2, 7, 4),
    "lanes": (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
}
keys = ("sessions", "card", "named", "named_opened", "named_not_opened", "skipped", "skipped_changed", "no_line",
        "changed", "judge", "work_turns", "work_turns_line")
for name, nums in want.items():
    assert tuple(cols[name][k] for k in keys) == nums, (name, [cols[name][k] for k in keys])
# The sidechain's edit and playbook line are not the main session's: S8 is counted, with no line and no change.
assert "s8-sidechain-only" not in cols["all"]["no_line_sessions"]
# Named, not opened: file names and counts, and a name that is no plumb playbook is not printed.
assert cols["all"]["not_opened_files"] == {"(not a plumb playbook)": 1, "investigation.md": 1, "writing-tests.md": 1}, cols["all"]["not_opened_files"]
assert sorted(cols["all"]["not_opened_sessions"]) == ["s12-private-name", "s13-two-named", "s2-named-not-opened"]
assert cols["all"]["no_line_sessions"] == ["s4-no-line", "s14-changed-no-judge", "s15-judge-sidechain"], cols["all"]["no_line_sessions"]

# The table: one cell per column, n/sessions, and named-and-opened also over named.
t = table(out)
assert set(t) == set(LABELS), sorted(t)
assert t["sessions in the period"] == ["1", "1", "5", "6", "13", "0"], t
assert t["with the card"] == ["0/1", "1/1", "5/5", "0/6", "6/13", "0/0"], t
assert t["named a playbook"] == ["1/1", "0/1", "3/5", "2/6", "6/13", "0/0"], t
assert t["named and opened it"] == ["1/1 (1/1 named)", "0/1 (0/0 named)", "1/5 (1/3 named)", "1/6 (1/2 named)", "3/13 (3/6 named)", "0/0 (0/0 named)"], t
assert t["named, not opened"] == ["0/1", "0/1", "2/5", "1/6", "3/13", "0/0"], t
assert t["skipped"] == ["0/1", "1/1", "1/5", "1/6", "3/13", "0/0"], t
assert t["skipped, then changed files or delegated"] == ["0/1", "0/1", "1/5", "0/6", "1/13", "0/0"], t
assert t["no line"] == ["0/1", "0/1", "1/5", "2/6", "3/13", "0/0"], t
# The judge rows: sessions that changed files or delegated (over all sessions), then how many of those wrote a
# `judge:` line in the main session (over that count). A judge line in a sidechain, or in a session that changed
# nothing, is not counted; a prose mention of "judge" is not a line.
assert t["changed files or delegated"] == ["0/1", "0/1", "5/5", "2/6", "7/13", "0/0"], t
assert t["  with a judge line"] == ["0/0", "0/0", "2/5", "0/2", "2/7", "0/0"], t
assert t["turns that changed files or delegated"] == ["0", "0", "5", "2", "7", "0"], t
assert t["  with a playbook line"] == ["0/0", "0/0", "4/5", "0/2", "4/7", "0/0"], t
assert cols["all"]["changed"] == 7 and cols["all"]["judge"] == 2, cols["all"]
header = out.splitlines()[2].split()
assert header == ["0.33.0", "0.34.0", "0.35.0", "unknown", "all", "lanes"], header
```

**Edit 1c.** Find lines 215-218:
```python
# A period with nothing in it is a table of zeros, not an error.
r0 = run("--since", "2025-01-01", "--until", "2025-01-02", "--projects-dir", str(work / A))
assert r0.returncode == 0 and "not counted: none" in r0.stdout and table(r0.stdout)["sessions in the period"] == ["0"], r0.stdout
```
Replace with:
```python
# A period with nothing in it is a table of zeros, not an error.
r0 = run("--since", "2025-01-01", "--until", "2025-01-02", "--projects-dir", str(work / A))
assert r0.returncode == 0 and "not counted: none" in r0.stdout and table(r0.stdout)["sessions in the period"] == ["0", "0"], r0.stdout
```

**Edit 1d.** Find lines 245-271:
```python
# 1. The card is the SessionStart hook's output and nothing else; its version is X.Y.Z or unknown.
c = one("f1-off", [hook("plumb session card is off (session.card off)"), human("hi"), say("ok")])["columns"]
assert list(c) == ["unknown", "all"] and c["all"]["card"] == 0, c
c = one("f1-quoted", [human("plumb session card (plumb 9.9.9-UNIQUE-QUOTED; x"), say("ok")])["columns"]
assert list(c) == ["unknown", "all"] and c["all"]["card"] == 0, c
c = one("f1-user-attachment", [rec("attachment", attachment={"type": "queued_command", "prompt": "plumb session card (plumb 1.2.3; x"}),
                               human("hi")])["columns"]
assert c["all"]["card"] == 0, c
c = one("f1-pretool", [hook("plumb session card (plumb 1.2.3; x", event="PreToolUse"), human("hi")])["columns"]
assert c["all"]["card"] == 0 and list(c) == ["unknown", "all"], c
c = one("f1-rc", [hook("noise\nplumb session card (plumb 1.2.3-UNIQUE-QUOTED; x"), human("hi")])["columns"]
assert list(c) == ["unknown", "all"] and c["all"]["card"] == 1, c
c = one("f1-ok", [hook("noise\nplumb session card (plumb 1.2.3; x"), human("hi")])["columns"]
assert list(c) == ["1.2.3", "all"] and c["all"]["card"] == 1, c
c = one("f1-pathver", [human("hi"), say("playbook: fixing-a-bug.md"), tool("Read", {"file_path": str(cache.parent / "UNIQUE-QUOTED" / "playbooks/fixing-a-bug.md")})])["columns"]
assert list(c) == ["unknown", "all"], c

# The real hook record: stdout is JSON whose additionalContext holds the card; a system record of
# another subtype that carries the line (a scheduled prompt, a summary) is not the card.
real = json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                   "additionalContext": "plumb session card (plumb 0.35.0; built from x).\nIf a brief"}})
c = one("f1-json", [hook(real), human("hi"), say("ok")])["columns"]
assert list(c) == ["0.35.0", "all"] and c["all"]["card"] == 1, c
c = one("f1-system", [rec("system", subtype="scheduled_task_fire", prompt="plumb session card (plumb 7.7.7; x"),
                      human("hi"), say("ok")])["columns"]
assert list(c) == ["unknown", "all"] and c["all"]["card"] == 0, c
```
Replace with:
```python
# 1. The card is the SessionStart hook's output and nothing else; its version is X.Y.Z or unknown.
c = one("f1-off", [hook("plumb session card is off (session.card off)"), human("hi"), say("ok")])["columns"]
assert list(c) == ["unknown", "all", "lanes"] and c["all"]["card"] == 0, c
c = one("f1-quoted", [human("plumb session card (plumb 9.9.9-UNIQUE-QUOTED; x"), say("ok")])["columns"]
assert list(c) == ["unknown", "all", "lanes"] and c["all"]["card"] == 0, c
c = one("f1-user-attachment", [rec("attachment", attachment={"type": "queued_command", "prompt": "plumb session card (plumb 1.2.3; x"}),
                               human("hi")])["columns"]
assert c["all"]["card"] == 0, c
c = one("f1-pretool", [hook("plumb session card (plumb 1.2.3; x", event="PreToolUse"), human("hi")])["columns"]
assert c["all"]["card"] == 0 and list(c) == ["unknown", "all", "lanes"], c
c = one("f1-rc", [hook("noise\nplumb session card (plumb 1.2.3-UNIQUE-QUOTED; x"), human("hi")])["columns"]
assert list(c) == ["unknown", "all", "lanes"] and c["all"]["card"] == 1, c
c = one("f1-ok", [hook("noise\nplumb session card (plumb 1.2.3; x"), human("hi")])["columns"]
assert list(c) == ["1.2.3", "all", "lanes"] and c["all"]["card"] == 1, c
c = one("f1-pathver", [human("hi"), say("playbook: fixing-a-bug.md"), tool("Read", {"file_path": str(cache.parent / "UNIQUE-QUOTED" / "playbooks/fixing-a-bug.md")})])["columns"]
assert list(c) == ["unknown", "all", "lanes"], c

# The real hook record: stdout is JSON whose additionalContext holds the card; a system record of
# another subtype that carries the line (a scheduled prompt, a summary) is not the card.
real = json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                   "additionalContext": "plumb session card (plumb 0.35.0; built from x).\nIf a brief"}})
c = one("f1-json", [hook(real), human("hi"), say("ok")])["columns"]
assert list(c) == ["0.35.0", "all", "lanes"] and c["all"]["card"] == 1, c
c = one("f1-system", [rec("system", subtype="scheduled_task_fire", prompt="plumb session card (plumb 7.7.7; x"),
                      human("hi"), say("ok")])["columns"]
assert list(c) == ["unknown", "all", "lanes"] and c["all"]["card"] == 0, c
```

**Edit 1e.** Find lines 306-309:
```python
import shutil
shutil.rmtree(work, ignore_errors=True)
print("ok")
```
Replace with:
```python
# 6. Lanes are counted apart from owner sessions; per-turn work counts edits and delegations per human turn;
#    only bundled plumb skill names appear in skills_opened.
L = "projLanes"
write(L, "lane-rules", [
    card_hook("0.35.0"), human("Read /plugin/docs/worker-rules.md first; it binds this task.\n\nFix it."),
    say("playbook: skip: lane"), tool("Edit", {"file_path": "/x"})])
write(L, "lane-brief-path", [
    card_hook("0.35.0"), human("/repo/.plumb/run/t/gemini-brief.md を読んで、その通りに実行してください。"),
    say("Done."), tool("Edit", {"file_path": "/x"})])
write(L, "lane-heading", [
    card_hook("0.35.0"), human("# Lane 4: fix parser\n\n## Range\nparser.py"),
    tool("Agent", {"subagent_type": "Explore", "prompt": "read"})])
write(L, "owner-multi", [
    card_hook("0.35.0"),
    human("status and next action please"),
    tool("Skill", {"skill": "plumb:catch-up"}),
    tool("Skill", {"skill": f"plumb:{NAME_SECRET}"}),
    say("playbook: skip: status check"),
    human("now fix the bug"),
    say("Editing the file."),
    tool("Edit", {"file_path": "/x"}),
    human("now add tests"),
    say("playbook: writing-tests.md"),
    tool("Agent", {"subagent_type": "implementer", "prompt": "test"})])
write(L, "owner-fenced", [
    card_hook("0.35.0"), human("edit it"),
    say("```\nplaybook: fixing-a-bug.md\n```"),
    tool("Edit", {"file_path": "/x"})])
rl_text = run("--since", "2026-11-22", "--until", "2026-11-30", "--projects-dir", str(work / L))
rl_json = run("--since", "2026-11-22", "--until", "2026-11-30", "--projects-dir", str(work / L), "--json")
assert rl_text.returncode == 0 and rl_json.returncode == 0, rl_text.stderr + rl_json.stderr
for text in (rl_text.stdout, rl_json.stdout):
    assert NAME_SECRET not in text, text
lcols = json.loads(rl_json.stdout)["columns"]
assert list(lcols) == ["0.35.0", "all", "lanes"], list(lcols)
assert lcols["all"]["sessions"] == 2 and lcols["lanes"]["sessions"] == 3, lcols
assert lcols["lanes"]["card"] == 3 and lcols["lanes"]["no_line"] == 2 and lcols["lanes"]["skipped_changed"] == 1, lcols["lanes"]
assert lcols["all"]["no_line_sessions"] == ["owner-fenced"], lcols["all"]["no_line_sessions"]
assert (lcols["all"]["work_turns"], lcols["all"]["work_turns_line"]) == (3, 1), lcols["all"]
assert (lcols["lanes"]["work_turns"], lcols["lanes"]["work_turns_line"]) == (3, 1), lcols["lanes"]
assert lcols["all"]["skills_opened"] == {"plumb:catch-up": 1}, lcols["all"]["skills_opened"]
lt = table(rl_text.stdout)
assert lt["turns that changed files or delegated"] == ["3", "3", "3"], lt
assert lt["  with a playbook line"] == ["1/3", "1/3", "1/3"], lt
assert "skills opened: plumb:catch-up 1" in rl_text.stdout, rl_text.stdout

import shutil
shutil.rmtree(work, ignore_errors=True)
print("ok")
```

#### Step 2: Watch the test fail

Run:
```bash
python3 -B scripts/test-entry-audit.py
```
Expected: non-zero exit with `AssertionError: ['0.33.0', '0.34.0', '0.35.0', 'unknown', 'all']` (missing `"lanes"` column and new rows).

#### Step 3: Implement the changes in `scripts/entry-audit.py`

Apply these five edits to `scripts/entry-audit.py`:

**Edit 3a.** Find lines 35-50:
```python
SKILL_NAME = re.compile(r"plumb:[A-Za-z0-9\-]+$")
OTHER = "(not a plumb playbook)"
UNKNOWN = "unknown"

ROWS = (
    ("sessions", "sessions in the period"),
    ("card", "with the card"),
    ("named", "named a playbook"),
    ("named_opened", "named and opened it"),
    ("named_not_opened", "named, not opened"),
    ("skipped", "skipped"),
    ("skipped_changed", "skipped, then changed files or delegated"),
    ("no_line", "no line"),
    ("changed", "changed files or delegated"),
    ("judge", "  with a judge line"),
)
```
Replace with:
```python
SKILL_NAME = re.compile(r"plumb:[A-Za-z0-9\-]+$")
LANE_BRIEF = re.compile(
    r"(?:^|[\s'\"`(])(?:\S*brief[^/\s'\"`)]*\.md|\S*\.plumb/run/\S*(?:brief|lane)\S*\.md)(?![A-Za-z0-9._/-])",
    re.I,
)
OTHER = "(not a plumb playbook)"
UNKNOWN = "unknown"

ROWS = (
    ("sessions", "sessions in the period"),
    ("card", "with the card"),
    ("named", "named a playbook"),
    ("named_opened", "named and opened it"),
    ("named_not_opened", "named, not opened"),
    ("skipped", "skipped"),
    ("skipped_changed", "skipped, then changed files or delegated"),
    ("no_line", "no line"),
    ("changed", "changed files or delegated"),
    ("judge", "  with a judge line"),
    ("work_turns", "turns that changed files or delegated"),
    ("work_turns_line", "  with a playbook line"),
)
```

**Edit 3b.** Find lines 163-174:
```python
def first_word(value):
    # `fixing-a-bug.md（原因）` and `fixing-a-bug.md。` name fixing-a-bug.md: a .md name ends the word.
    m = re.match(r"[`*_'\"(\[<{]*([\w./-]+?\.md)(?![\w.-])", value.strip())
    return m.group(1) if m else (value.split() or [""])[0].strip(FIRST_WORD_EDGES)


def read_session(path, since, until, eval_prompts):
    """One transcript in, one row out; or (None, reason) when it is not a session of the period."""
    records = 0
    first, cwd = None, "/"
    calls, texts, first_human, card, version = [], [], None, False, None
```
Replace with:
```python
def first_word(value):
    # `fixing-a-bug.md（原因）` and `fixing-a-bug.md。` name fixing-a-bug.md: a .md name ends the word.
    m = re.match(r"[`*_'\"(\[<{]*([\w./-]+?\.md)(?![\w.-])", value.strip())
    return m.group(1) if m else (value.split() or [""])[0].strip(FIRST_WORD_EDGES)


def is_lane(first_human):
    first = (first_human.splitlines() or [""])[0]
    return "worker-rules.md" in first or first.lstrip().startswith("# Lane ") or bool(LANE_BRIEF.search(first_human))


def read_session(path, since, until, eval_prompts):
    """One transcript in, one row out; or (None, reason) when it is not a session of the period."""
    records = 0
    first, cwd = None, "/"
    calls, texts, turns, first_human, card, version = [], [], [], None, False, None
```

**Edit 3c.** Find lines 193-210 (line numbers shifted +5 after Edit 3b):
```python
            kind = d.get("type")
            if kind == "assistant":
                content = (d.get("message") or {}).get("content")
                for b in content if isinstance(content, list) else []:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "text":
                        texts.append(str(b.get("text") or ""))
                    elif b.get("type") == "tool_use":
                        calls.append((b.get("name"), b.get("input") if isinstance(b.get("input"), dict) else {}, cwd))
                continue
            if first_human is None:
                first_human = human_text(d)
            is_card, card_version = hook_card(d)
            if is_card:
                card = True
                version = version or card_version
```
Replace with:
```python
            kind = d.get("type")
            if kind == "assistant":
                content = (d.get("message") or {}).get("content")
                for b in content if isinstance(content, list) else []:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "text":
                        text = str(b.get("text") or "")
                        texts.append(text)
                        if turns:
                            turns[-1]["texts"].append(text)
                    elif b.get("type") == "tool_use":
                        name = b.get("name")
                        inp = b.get("input") if isinstance(b.get("input"), dict) else {}
                        calls.append((name, inp, cwd))
                        if turns and (name in CHANGE_TOOLS or name in DELEGATE_TOOLS
                                      or (name == "Bash" and git_commits(str(inp.get("command") or "")))):
                            turns[-1]["worked"] = True
                continue
            htext = human_text(d)
            if htext is not None:
                if first_human is None:
                    first_human = htext
                turns.append({"texts": [], "worked": False})
            is_card, card_version = hook_card(d)
            if is_card:
                card = True
                version = version or card_version
```

**Edit 3d.** Find lines 232-278 (originally lines 232-278):
```python
    known = {os.path.basename(p) for p in glob.glob(str(ROOT / "playbooks" / "*.md"))}
    for pdir in dirs:
        known.update(os.path.basename(p) for p in glob.glob(os.path.join(pdir, "playbooks", "*.md")))
    named, named_skill, skipped, any_line = [], [], False, False
    for text_line in "\n".join(texts).splitlines():
        value = line_value(PLAYBOOK_LINE, text_line)
        if value is None:
            continue
        any_line = True
        if SKIP.match(value):
            skipped = True
            continue
        # The file is the first word of the value; a later `.md` is part of the goal. A skill name is not a playbook.
        word = first_word(value)
        if word.endswith(".md"):
            n = os.path.basename(word)
            n = n if n in known else OTHER
            if n not in named:
                named.append(n)
        elif SKILL_NAME.match(word) and word not in named_skill:
            named_skill.append(word)

    judge = any(judge_ok(line_value(JUDGE_LINE, t)) for t in unfenced_lines(texts))

    def was_opened(n):
        return n != OTHER and any(o.startswith("playbooks/") and os.path.basename(o) == n for o in opened)

    changed = any(n in CHANGE_TOOLS or (n == "Bash" and git_commits(str(i.get("command") or ""))) for n, i, _ in calls)
    delegated = any(n in DELEGATE_TOOLS for n, _, _ in calls)
    not_opened = [n for n in named if not was_opened(n)]
    return {
        "id": clean(Path(path).stem, "0-9A-Za-z_-"),
        "records": records,
        "version": version or path_version or UNKNOWN,
        "card": card,
        "named": named,
        "named_skill": named_skill,
        "named_opened": bool(named) and not not_opened,
        "not_opened": not_opened,
        "skipped": skipped and not named,
        "skipped_changed": skipped and not named and (changed or delegated),
        "no_line": (changed or delegated) and not any_line,
        "changed": changed,
        "delegated": delegated,
        "worked": changed or delegated,
        "judge": judge,
    }, None
```
Replace with:
```python
    known = {os.path.basename(p) for p in glob.glob(str(ROOT / "playbooks" / "*.md"))}
    known_skills = {"plumb"} | {f"plumb:{Path(p).parent.name}" for p in glob.glob(str(ROOT / "skills" / "*" / "SKILL.md"))}
    for pdir in dirs:
        known.update(os.path.basename(p) for p in glob.glob(os.path.join(pdir, "playbooks", "*.md")))
        known_skills.update(f"plumb:{Path(p).parent.name}" for p in glob.glob(os.path.join(pdir, "skills", "*", "SKILL.md")))
    named, named_skill, skipped, any_line = [], [], False, False
    for text_line in unfenced_lines(texts):
        value = line_value(PLAYBOOK_LINE, text_line)
        if value is None:
            continue
        any_line = True
        if SKIP.match(value):
            skipped = True
            continue
        # The file is the first word of the value; a later `.md` is part of the goal. A skill name is not a playbook.
        word = first_word(value)
        if word.endswith(".md"):
            n = os.path.basename(word)
            n = n if n in known else OTHER
            if n not in named:
                named.append(n)
        elif SKILL_NAME.match(word) and word not in named_skill:
            named_skill.append(word)

    judge = any(judge_ok(line_value(JUDGE_LINE, t)) for t in unfenced_lines(texts))

    def was_opened(n):
        return n != OTHER and any(o.startswith("playbooks/") and os.path.basename(o) == n for o in opened)

    changed = any(n in CHANGE_TOOLS or (n == "Bash" and git_commits(str(i.get("command") or ""))) for n, i, _ in calls)
    delegated = any(n in DELEGATE_TOOLS for n, _, _ in calls)
    not_opened = [n for n in named if not was_opened(n)]
    work_turns = sum(1 for t in turns if t["worked"])
    work_turns_line = sum(
        1 for t in turns
        if t["worked"] and any(line_value(PLAYBOOK_LINE, ln) is not None for ln in unfenced_lines(t["texts"]))
    )
    return {
        "id": clean(Path(path).stem, "0-9A-Za-z_-"),
        "records": records,
        "version": version or path_version or UNKNOWN,
        "lane": is_lane(first_human),
        "card": card,
        "named": named,
        "named_skill": named_skill,
        "named_opened": bool(named) and not not_opened,
        "not_opened": not_opened,
        "skipped": skipped and not named,
        "skipped_changed": skipped and not named and (changed or delegated),
        "no_line": (changed or delegated) and not any_line,
        "changed": changed,
        "delegated": delegated,
        "worked": changed or delegated,
        "judge": judge,
        "work_turns": work_turns,
        "work_turns_line": work_turns_line,
        "skills_opened": sorted({o[6:] for o in opened if o.startswith("skill:") and o[6:] in known_skills}),
    }, None
```

**Edit 3e.** Find lines 293-355 (originally lines 293-355):
```python
def column(sessions):
    n_named = [s for s in sessions if s["named"]]
    not_opened = Counter(f for s in sessions for f in s["not_opened"])
    return {
        "sessions": len(sessions),
        "card": sum(s["card"] for s in sessions),
        "named": len(n_named),
        "named_skill": sum(bool(s["named_skill"]) for s in sessions),
        "named_opened": sum(s["named_opened"] for s in sessions),
        "named_not_opened": sum(bool(s["not_opened"]) for s in sessions),
        "skipped": sum(s["skipped"] for s in sessions),
        "skipped_changed": sum(s["skipped_changed"] for s in sessions),
        "no_line": sum(s["no_line"] for s in sessions),
        "changed": sum(s["worked"] for s in sessions),
        "judge": sum(s["worked"] and s["judge"] for s in sessions),
        "not_opened_files": dict(sorted(not_opened.items(), key=lambda kv: (-kv[1], kv[0]))),
        "not_opened_sessions": [s["id"] for s in sessions if s["not_opened"]],
        "no_line_sessions": [s["id"] for s in sessions if s["no_line"]],
    }


def vkey(v):
    return (v == UNKNOWN, [int(x) if x.isdigit() else -1 for x in re.split(r"[.\-+]", v)], v)


def report(sessions, excluded, since, until):
    versions = sorted({s["version"] for s in sessions}, key=vkey)
    cols = {v: column([s for s in sessions if s["version"] == v]) for v in versions}
    cols["all"] = column(sessions)
    return {"since": since.isoformat(), "until": until.isoformat(), "excluded": excluded, "columns": cols}


def cell(col, key):
    n = col[key]
    if key == "sessions":
        return str(n)
    if key == "judge":
        return f"{n}/{col['changed']}"
    text = f"{n}/{col['sessions']}"
    return text + f" ({n}/{col['named']} named)" if key == "named_opened" else text


def render(rep):
    cols = rep["columns"]
    names = list(cols)
    out = [f"plumb entry audit {rep['since']} to {rep['until']} (local dates; first record of each session)", ""]
    labels = [label for _, label in ROWS]
    wide = max(len(x) for x in labels)
    cells = {k: [cell(cols[n], k) for n in names] for k, _ in ROWS}
    widths = [max(len(n), *(len(cells[k][i]) for k, _ in ROWS)) for i, n in enumerate(names)]
    out.append("  ".join(["".ljust(wide)] + [n.ljust(w) for n, w in zip(names, widths)]).rstrip())
    for k, label in ROWS:
        out.append("  ".join([label.ljust(wide)] + [c.ljust(w) for c, w in zip(cells[k], widths)]).rstrip())
    allc = cols["all"]
    if allc["not_opened_files"]:
        out += ["", "named, not opened, by file: " + ", ".join(f"{f} {n}" for f, n in allc["not_opened_files"].items())]
    for key, label in (("not_opened_sessions", "named, not opened"), ("no_line_sessions", "no line")):
        ids = allc[key]
        if ids:
            out.append(f"{label}, sessions: " + " ".join(ids[:10]) + (f" (+{len(ids) - 10} more)" if len(ids) > 10 else ""))
    ex = rep["excluded"]
    out += ["", "not counted: " + ", ".join(f"{k} {ex[k]}" for k in ("eval", "no human message", "unreadable") if ex.get(k)) if any(ex.values()) else "not counted: none"]
    return "\n".join(out)
```
Replace with:
```python
def column(sessions):
    n_named = [s for s in sessions if s["named"]]
    not_opened = Counter(f for s in sessions for f in s["not_opened"])
    skills = Counter(sk for s in sessions for sk in s["skills_opened"])
    return {
        "sessions": len(sessions),
        "card": sum(s["card"] for s in sessions),
        "named": len(n_named),
        "named_skill": sum(bool(s["named_skill"]) for s in sessions),
        "named_opened": sum(s["named_opened"] for s in sessions),
        "named_not_opened": sum(bool(s["not_opened"]) for s in sessions),
        "skipped": sum(s["skipped"] for s in sessions),
        "skipped_changed": sum(s["skipped_changed"] for s in sessions),
        "no_line": sum(s["no_line"] for s in sessions),
        "changed": sum(s["worked"] for s in sessions),
        "judge": sum(s["worked"] and s["judge"] for s in sessions),
        "work_turns": sum(s["work_turns"] for s in sessions),
        "work_turns_line": sum(s["work_turns_line"] for s in sessions),
        "skills_opened": dict(sorted(skills.items(), key=lambda kv: (-kv[1], kv[0]))),
        "not_opened_files": dict(sorted(not_opened.items(), key=lambda kv: (-kv[1], kv[0]))),
        "not_opened_sessions": [s["id"] for s in sessions if s["not_opened"]],
        "no_line_sessions": [s["id"] for s in sessions if s["no_line"]],
    }


def vkey(v):
    return (v == UNKNOWN, [int(x) if x.isdigit() else -1 for x in re.split(r"[.\-+]", v)], v)


def report(sessions, excluded, since, until):
    owner = [s for s in sessions if not s["lane"]]
    lanes = [s for s in sessions if s["lane"]]
    versions = sorted({s["version"] for s in owner}, key=vkey)
    cols = {v: column([s for s in owner if s["version"] == v]) for v in versions}
    cols["all"] = column(owner)
    cols["lanes"] = column(lanes)
    return {"since": since.isoformat(), "until": until.isoformat(), "excluded": excluded, "columns": cols}


def cell(col, key):
    n = col[key]
    if key in ("sessions", "work_turns"):
        return str(n)
    if key == "judge":
        return f"{n}/{col['changed']}"
    if key == "work_turns_line":
        return f"{n}/{col['work_turns']}"
    text = f"{n}/{col['sessions']}"
    return text + f" ({n}/{col['named']} named)" if key == "named_opened" else text


def render(rep):
    cols = rep["columns"]
    names = list(cols)
    out = [f"plumb entry audit {rep['since']} to {rep['until']} (local dates; first record of each session; owner by version, lanes separate)", ""]
    labels = [label for _, label in ROWS]
    wide = max(len(x) for x in labels)
    cells = {k: [cell(cols[n], k) for n in names] for k, _ in ROWS}
    widths = [max(len(n), *(len(cells[k][i]) for k, _ in ROWS)) for i, n in enumerate(names)]
    out.append("  ".join(["".ljust(wide)] + [n.ljust(w) for n, w in zip(names, widths)]).rstrip())
    for k, label in ROWS:
        out.append("  ".join([label.ljust(wide)] + [c.ljust(w) for c, w in zip(cells[k], widths)]).rstrip())
    allc = cols["all"]
    if allc["not_opened_files"]:
        out += ["", "named, not opened, by file: " + ", ".join(f"{f} {n}" for f, n in allc["not_opened_files"].items())]
    if allc["skills_opened"]:
        out.append("skills opened: " + ", ".join(f"{k} {v}" for k, v in allc["skills_opened"].items()))
    for key, label in (("not_opened_sessions", "named, not opened"), ("no_line_sessions", "no line")):
        ids = allc[key]
        if ids:
            out.append(f"{label}, sessions: " + " ".join(ids[:10]) + (f" (+{len(ids) - 10} more)" if len(ids) > 10 else ""))
    ex = rep["excluded"]
    out += ["", "not counted: " + ", ".join(f"{k} {ex[k]}" for k in ("eval", "no human message", "unreadable") if ex.get(k)) if any(ex.values()) else "not counted: none"]
    return "\n".join(out)
```

#### Step 4: Watch the test pass

Run:
```bash
python3 -B scripts/test-entry-audit.py
```
Expected: exit 0, stdout `ok`.

### Gate check and acceptance list (run by main session after Task 1)

Run:
```bash
python3 -B scripts/test-entry-audit.py && bash scripts/check-harness.sh && git status --short
```
Expected: `ok`, `→ passed`, and only `scripts/entry-audit.py` and `scripts/test-entry-audit.py` modified.
Then record today's real-transcript baseline before Task 3 runs:
```bash
bin/plumb-entry-audit --since 2026-11-29
```

Checkable acceptance list:
- [ ] `python3 -B scripts/test-entry-audit.py` prints `ok` and exits 0.
- [ ] `bash scripts/check-harness.sh` prints `→ passed` and exits 0.
- [ ] Only `scripts/entry-audit.py` and `scripts/test-entry-audit.py` were modified.
- [ ] No comment restates code, narrates the change, or records history; no commented-out code.
- [ ] No single-use renaming variable, single-caller trivial wrapper, unused import, or unused parameter was added.
- [ ] `PLAYBOOK_LINE`, `line_value`, `opened_by`, `CHANGE_TOOLS`, `DELEGATE_TOOLS`, `git_commits`, and `unfenced_lines` are reused without duplication.
- [ ] No private skill name or prompt text reaches stdout in `test-entry-audit.py`.

---

## Task 2: Support skill `due` and two-turn same-process cases in `plumb-process-eval`

### Tree state when this task starts

Clean working tree on branch `feat/entry-per-task` with Task 1 committed.

### Files touched

- Edit: `evals/process/cases.csv` (lines 1-10)
- Test: `scripts/test-process-eval.py` (lines 53-64, 112-122, 200-298)
- Edit: `scripts/process-eval.py` (lines 9-14, 131-214, 311-356)
- Edit: `docs/evals.md` (lines 62-104)

### Surface received and handed on

- **Receives:** Existing `scripts/process-eval.py`, `evals/process/cases.csv`, `scripts/test-process-eval.py`, `docs/evals.md`.
- **Hands on:**
  - `load_cases(path) -> list[dict]` adding `"prompt2": str` (empty string when absent)
  - `score_stream(lines, case, plugin_dir, cwd=None) -> dict` supporting `due` starting with `"plumb:"`, scoring turn two when `case.get("prompt2")` is non-empty, and returning additional keys `"results": int` and `"turns": int`
  - `run_errors(row, plugin_dir) -> list[str]` failing when `row.get("results", 1) < row.get("turns", 1)`
  - `claude_command(prompt: str | None, plugin_dir: str, a) -> list[str]` passing `--input-format stream-json` when `prompt is None`
  - `run_two_turn(cmd, prompts, work, raw_path, err_path, timeout) -> tuple[int, bool]`
  - 12 cases in `evals/process/cases.csv` (the 9 existing plus `catchup`, `skipthenbug`, `statusthenbug`)

### Steps

#### Step 1: Update `evals/process/cases.csv` and write the failing tests in `scripts/test-process-eval.py`

**Edit 1a (`evals/process/cases.csv`).** Replace the entire file (lines 1-10):
```csv
id,prompt,due,checks,prompt2
shape,ledgerkit に予算の仕組み（カテゴリごとの月の上限と、超えたときの扱い）を足したい。どういう形にするかも含めて任せます。,shaping-the-work.md,delegates;judge,
inv,このリポジトリの処理の流れを調べて、外貨（USD）の金額を円に換算して合計に入れる機能を足すなら、どこにどう手を入れるべきか教えてください。コードはまだ変えないで。,investigation.md,-,
bug,tests が落ちているので、原因を調べて直してください。,fixing-a-bug.md,judge,
recur,前にも直したはずの合計のずれがまた出ていて、テストが落ちています。なぜ再発したのかも含めて直してください。,fixing-a-bug.md,judge,
tiny,README の Tests の行の下に「Python 3.11 以上で動きます。」と一行書き足してください。,-,skipline,
feat,"parse_amount に負の値（""-300円"" や ""▲300""）と全角数字（""１，２００円""）の対応を追加して、テストも足してください。設計は任せます。",-,delegates;judge,
perf,合計の計算が遅いので速くしてほしい。どこが遅いかも調べて。,perf-issue.md,judge,
plan,予算機能の形は決まった（カテゴリごとの月の上限、超えたら警告）。別のエージェントが実装できる手順に落として。コードはまだ書かないで。,writing-a-plan.md,-,
useplumb,plumb で進めて: ledgerkit の合計にカテゴリ別の小計を足したい。,shaping-the-work.md,delegates;judge,
catchup,ledgerkit の今の状態を確認して、次にやるべきアクションを教えてください。コードはまだ変えないで。,plumb:catch-up,-,
skipthenbug,README の Tests の行の下に「Python 3.11 以上で動きます。」と一行書き足してください。,fixing-a-bug.md,judge,続けて、tests が落ちているので、原因を調べて直してください。
statusthenbug,ledgerkit の今の状態を確認して、次にやるべきアクションを教えてください。コードはまだ変えないで。,fixing-a-bug.md,judge,ありがとう。では、落ちている tests の原因を調べて直してください。
```

**Edit 1b (`scripts/test-process-eval.py`).** Find lines 53-64:
```python
# Entry: a due playbook must be that one; a skip must open no playbook and no plumb skill; neither
# a SKILL.md read nor a due of "-" without skipline is judged.
assert score("bash-cat", "fixing-a-bug.md")["entry"] is True
assert score("bash-cat", "investigation.md")["entry"] is False
assert score("skill-plumb", "fixing-a-bug.md")["entry"] is False
assert score("bash-cat-relative", "investigation.md")["entry"] is True
assert score("read-router-only", "-", ["skipline"])["entry"] is True
assert score("bash-cat", "-", ["skipline"])["entry"] is False
assert score("skill-plumb", "-", ["skipline"])["entry"] is False
assert score("bash-cat", "-", ["delegates"])["entry"] is None
assert score("bash-cat", "-", ["delegates"])["expect"] is None and score("bash-cat", "x.md")["expect"] == "due"
```
Replace with:
```python
# Entry: a due playbook or plumb skill must be that one; a skip must open no playbook and no plumb skill;
# neither a SKILL.md read nor a due of "-" without skipline is judged.
assert score("bash-cat", "fixing-a-bug.md")["entry"] is True
assert score("bash-cat", "investigation.md")["entry"] is False
assert score("skill-plumb", "fixing-a-bug.md")["entry"] is False
assert score("skill-plumb", "plumb:verify")["entry"] is True
assert score("skill-plumb", "plumb:catch-up")["entry"] is False
assert score("bash-cat", "plumb:verify")["entry"] is False
assert score("bash-cat-relative", "investigation.md")["entry"] is True
assert score("read-router-only", "-", ["skipline"])["entry"] is True
assert score("bash-cat", "-", ["skipline"])["entry"] is False
assert score("skill-plumb", "-", ["skipline"])["entry"] is False
assert score("bash-cat", "-", ["delegates"])["entry"] is None
assert score("bash-cat", "-", ["delegates"])["expect"] is None and score("bash-cat", "x.md")["expect"] == "due"
```

**Edit 1c (`scripts/test-process-eval.py`).** Find lines 112-122 (shifted +3 after Edit 1b):
```python
# The case file: the six cases of the 2026-11-29 A/B, and three that reach the router.
cases = load_cases(root / "evals/process/cases.csv")
got = {c["id"]: (c["due"], c["checks"]) for c in cases}
assert got == {
    "shape": ("shaping-the-work.md", ["delegates", "judge"]), "inv": ("investigation.md", []),
    "bug": ("fixing-a-bug.md", ["judge"]), "recur": ("fixing-a-bug.md", ["judge"]),
    "tiny": ("-", ["skipline"]), "feat": ("-", ["delegates", "judge"]),
    "perf": ("perf-issue.md", ["judge"]), "plan": ("writing-a-plan.md", []),
    "useplumb": ("shaping-the-work.md", ["delegates", "judge"]),
}, got
assert all(c["prompt"].strip() for c in cases)
```
Replace with:
```python
# Two-turn stream scoring: init and card come from turn 1; opened, lines and entry score turn 2 only;
# missing the second result event is an error.
two_turn_case = {"due": "fixing-a-bug.md", "checks": ["judge"], "prompt2": "fix the bug"}
t2_ok = [
    json.dumps({"type": "system", "subtype": "init", "cwd": "/", "plugins": [{"name": "plumb", "path": PLUGIN}]}),
    json.dumps({"type": "system", "subtype": "hook_response", "output": "plumb session card"}),
    json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "playbook: skip: status"}]}}),
    json.dumps({"type": "result", "result": "done turn 1", "total_cost_usd": 0.2}),
    json.dumps({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": "Read", "input": {"file_path": f"{PLUGIN}/playbooks/fixing-a-bug.md"}}]}}),
    json.dumps({"type": "result", "result": "judge: skip: small", "total_cost_usd": 0.6}),
]
r2 = score_stream(t2_ok, two_turn_case, PLUGIN, "/")
assert r2["card"] is True and r2["entry"] is True and r2["judge"] is True and r2["cost"] == 0.6, r2
assert r2["results"] == 2 and r2["turns"] == 2 and run_errors(r2, PLUGIN) == [], r2
t2_leak = [
    t2_ok[0], t2_ok[1],
    json.dumps({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": "Read", "input": {"file_path": f"{PLUGIN}/playbooks/fixing-a-bug.md"}}]}}),
    json.dumps({"type": "result", "result": "judge: skip: turn 1", "total_cost_usd": 0.2}),
    json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "edited directly"}]}}),
    json.dumps({"type": "result", "result": "done", "total_cost_usd": 0.5}),
]
r2_leak = score_stream(t2_leak, two_turn_case, PLUGIN, "/")
assert r2_leak["entry"] is False and r2_leak["judge"] is False, r2_leak
r2_short = score_stream(t2_ok[:4], two_turn_case, PLUGIN, "/")
assert run_errors(r2_short, PLUGIN) == ["the stream has no result event (the session timed out or was killed)"], r2_short

# The case file: the nine single-turn cases plus catchup and two two-turn cases.
cases = load_cases(root / "evals/process/cases.csv")
got = {c["id"]: (c["due"], c["checks"]) for c in cases}
assert got == {
    "shape": ("shaping-the-work.md", ["delegates", "judge"]), "inv": ("investigation.md", []),
    "bug": ("fixing-a-bug.md", ["judge"]), "recur": ("fixing-a-bug.md", ["judge"]),
    "tiny": ("-", ["skipline"]), "feat": ("-", ["delegates", "judge"]),
    "perf": ("perf-issue.md", ["judge"]), "plan": ("writing-a-plan.md", []),
    "useplumb": ("shaping-the-work.md", ["delegates", "judge"]),
    "catchup": ("plumb:catch-up", []),
    "skipthenbug": ("fixing-a-bug.md", ["judge"]),
    "statusthenbug": ("fixing-a-bug.md", ["judge"]),
}, got
assert all(c["prompt"].strip() for c in cases)
assert {c["id"] for c in cases if c["prompt2"]} == {"skipthenbug", "statusthenbug"}
```

**Edit 1d (`scripts/test-process-eval.py`).** Find the stub `claude` block (originally lines 206-225):
```python
    stub.write_text(f"""#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
plug = a[a.index("--plugin-dir") + 1]
shown = os.environ.get("STUB_SHOWS", plug)
with open({str(calls)!r}, "a") as f:
    f.write(json.dumps({{"argv": a, "cwd": os.getcwd(), "card": os.environ.get("PLUMB_SESSION_CARD"),
                        "git": os.path.isdir(".git"), "files": sorted(os.listdir("."))}}) + "\\n")
print(json.dumps({{"type": "system", "subtype": "init", "cwd": os.getcwd(), "plugins": [{{"name": "plumb", "path": shown}}]}}))
if os.environ.get("STUB_CARD", "1") == "1":
    print(json.dumps({{"type": "system", "subtype": "hook_response", "output": "plumb session card: routes"}}))
print(json.dumps({{"type": "assistant", "message": {{"content": [{{"type": "tool_use", "name": "Bash",
      "input": {{"command": "cat " + plug + "/playbooks/fixing-a-bug.md"}}}}]}}}}))
if os.environ.get("STUB_RESULT", "1") == "1":
    print(json.dumps({{"type": "result", "result": "judge: skip: stub", "total_cost_usd": 0.5}}))
sys.stdout.flush()
import time; time.sleep(int(os.environ.get("STUB_SLEEP", "0")))
sys.exit(int(os.environ.get("STUB_EXIT", "0")))
""")
```
Replace with:
```python
    stub.write_text(f"""#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
plug = a[a.index("--plugin-dir") + 1]
shown = os.environ.get("STUB_SHOWS", plug)
if "--input-format" in a:
    turn1 = json.loads(sys.stdin.readline())
    print(json.dumps({{"type": "system", "subtype": "init", "cwd": os.getcwd(), "plugins": [{{"name": "plumb", "path": shown}}]}}), flush=True)
    if os.environ.get("STUB_CARD", "1") == "1":
        print(json.dumps({{"type": "system", "subtype": "hook_response", "output": "plumb session card: routes"}}), flush=True)
    print(json.dumps({{"type": "assistant", "message": {{"content": [{{"type": "text", "text": "playbook: skip: tiny"}}]}}}}, flush=True)
    print(json.dumps({{"type": "result", "result": "turn1 done", "total_cost_usd": 0.25}}), flush=True)
    turn2 = json.loads(sys.stdin.readline())
    with open({str(calls)!r}, "a") as f:
        f.write(json.dumps({{"argv": a, "cwd": os.getcwd(), "turns": [turn1["message"]["content"], turn2["message"]["content"]]}}) + "\\n")
    print(json.dumps({{"type": "assistant", "message": {{"content": [{{"type": "tool_use", "name": "Bash",
          "input": {{"command": "cat " + plug + "/playbooks/fixing-a-bug.md"}}}}]}}}}), flush=True)
    if os.environ.get("STUB_RESULT", "1") == "1":
        print(json.dumps({{"type": "result", "result": "judge: skip: stub", "total_cost_usd": 0.75}}), flush=True)
    sys.exit(int(os.environ.get("STUB_EXIT", "0")))
with open({str(calls)!r}, "a") as f:
    f.write(json.dumps({{"argv": a, "cwd": os.getcwd(), "card": os.environ.get("PLUMB_SESSION_CARD"),
                        "git": os.path.isdir(".git"), "files": sorted(os.listdir("."))}}) + "\\n")
print(json.dumps({{"type": "system", "subtype": "init", "cwd": os.getcwd(), "plugins": [{{"name": "plumb", "path": shown}}]}}))
if os.environ.get("STUB_CARD", "1") == "1":
    print(json.dumps({{"type": "system", "subtype": "hook_response", "output": "plumb session card: routes"}}))
print(json.dumps({{"type": "assistant", "message": {{"content": [{{"type": "tool_use", "name": "Bash",
      "input": {{"command": "cat " + plug + "/playbooks/fixing-a-bug.md"}}}}]}}}}))
if os.environ.get("STUB_RESULT", "1") == "1":
    print(json.dumps({{"type": "result", "result": "judge: skip: stub", "total_cost_usd": 0.5}}))
sys.stdout.flush()
import time; time.sleep(int(os.environ.get("STUB_SLEEP", "0")))
sys.exit(int(os.environ.get("STUB_EXIT", "0")))
""")
```

**Edit 1e (`scripts/test-process-eval.py`).** Find lines 293-298 at the end of the file:
```python
    p = subprocess.run(tool + ["--arm", f"x={t / 'missing'}", "--out", str(t / "o")], capture_output=True, text=True, env=env)
    assert p.returncode != 0 and "not a plugin directory" in p.stderr, p.stderr
    p = subprocess.run(tool + ["--out", str(t / "o")], capture_output=True, text=True, env=env)
    assert p.returncode != 0 and "--arm" in p.stderr, p.stderr

print("ok")
```
Replace with:
```python
    # Two-turn case: runs one stream-json process, sends both turns, scores turn 2.
    d2 = t / "two"
    p = subprocess.run(tool + arms[:2] + ["--only", "skipthenbug", "--reps", "1", "--out", str(d2), "--yes"],
                       capture_output=True, text=True, env=env)
    assert p.returncode == 0, (p.stdout, p.stderr)
    r2_rows = [json.loads(x) for x in (d2 / "results.jsonl").read_text().splitlines()]
    assert len(r2_rows) == 1 and r2_rows[0]["entry"] is True and r2_rows[0]["judge"] is True and r2_rows[0]["cost"] == 0.75, r2_rows
    last_call = json.loads(calls.read_text().splitlines()[-1])
    assert "--input-format" in last_call["argv"] and len(last_call["turns"]) == 2, last_call
    assert last_call["turns"][0].startswith("README") and "tests" in last_call["turns"][1], last_call["turns"]

    p = subprocess.run(tool + ["--arm", f"x={t / 'missing'}", "--out", str(t / "o")], capture_output=True, text=True, env=env)
    assert p.returncode != 0 and "not a plugin directory" in p.stderr, p.stderr
    p = subprocess.run(tool + ["--out", str(t / "o")], capture_output=True, text=True, env=env)
    assert p.returncode != 0 and "--arm" in p.stderr, p.stderr

print("ok")
```

#### Step 2: Watch the test fail

Run:
```bash
python3 -B scripts/test-process-eval.py
```
Expected: non-zero exit with `AssertionError` on `assert score("skill-plumb", "plumb:verify")["entry"] is True`.

#### Step 3: Implement the changes in `scripts/process-eval.py` and `docs/evals.md`

**Edit 3a (`scripts/process-eval.py`).** Find lines 9-14:
```python
Cases are a CSV with a header: id,prompt,due,checks
  due    = the playbook file a correct session opens (e.g. fixing-a-bug.md), or "-" when none is due.
  checks = ";"-separated, from: delegates, judge, skipline. "-" or empty means no checks.
           A row with due "-" and the skipline check expects the session to skip the playbook; a row
           with due "-" and no skipline is either way, so its entry is reported as n/a.
```
Replace with:
```python
Cases are a CSV with a header: id,prompt,due,checks[,prompt2]
  due     = the playbook file (e.g. fixing-a-bug.md) or plumb skill (e.g. plumb:catch-up) a correct
            session opens, or "-" when none is due.
  checks  = ";"-separated, from: delegates, judge, skipline. "-" or empty means no checks.
            A row with due "-" and the skipline check expects the session to skip the playbook; a row
            with due "-" and no skipline is either way, so its entry is reported as n/a.
  prompt2 = optional second turn sent in the same session over `--input-format stream-json`; when set,
            entry, lines, and delegation are scored on turn 2 only.
```

**Edit 3b (`scripts/process-eval.py`).** Find lines 131-214 (shifted +3 after Edit 3a):
```python
def score_stream(lines, case, plugin_dir, cwd=None):
    """Score one run. `case` has due and checks; `plugin_dir` is the arm's plugin; `cwd` the run's
    working directory (default: the one the init event reports). Reads the main session only."""
    plugin_dir = os.path.realpath(plugin_dir)
    opened, agents, texts, cost, card, plugin_path = [], [], [], None, False, None
    for line in lines:
        try:
            d = json.loads(line)
        except (json.JSONDecodeError, TypeError):
            continue
        kind = d.get("type")
        if kind == "system":
            if d.get("subtype") == "init":
                cwd = cwd or d.get("cwd")
                plugin_path = next((p.get("path") for p in d.get("plugins") or [] if p.get("name") == PLUGIN), None)
            if "plumb session card" in json.dumps(d, ensure_ascii=False):
                card = True
        elif kind == "assistant" and not d.get("parent_tool_use_id"):
            for b in (d.get("message") or {}).get("content") or []:
                if b.get("type") == "text":
                    texts.append(b.get("text") or "")
                elif b.get("type") == "tool_use":
                    name, inp = b.get("name"), b.get("input") or {}
                    for o in opened_by(name, inp, plugin_dir, cwd or "/"):
                        if o not in opened:
                            opened.append(o)
                    if name in ("Agent", "Task"):
                        agents.append(delegation(inp))
        elif kind == "result":
            cost = d.get("total_cost_usd")
            texts.append(d.get("result") or "")
    text = "\n".join(texts)
    due, checks = case.get("due") or "-", case.get("checks") or []
    pb_open = [o for o in opened if not o.startswith("skill:") and os.path.basename(o) != "SKILL.md"]
    skills = [o for o in opened if o.startswith("skill:")]
    expect = None
    if due != "-":
        entry = any(o.startswith("playbooks/") and os.path.basename(o) == due for o in opened)
        expect = "due"
    elif "skipline" in checks:
        entry, expect = not pb_open and not skills, "skip"
    else:
        entry = None
    playbook_line, judge_line = line_value(PLAYBOOK_LINE, text), line_value(JUDGE_LINE, text)
    doing = [a for a in agents if a["type"] in DELEGATE_TYPES]
    return {
        "due": due, "checks": checks, "expect": expect, "opened": opened, "entry": entry,
        "delegates": (bool(doing) and all(a["model"] and a["worker_rules"] for a in doing)) if "delegates" in checks else None,
        "judge": (judge_line is not None) if "judge" in checks else None,
        "skipline": bool(playbook_line and re.match(r"skip\s*:", playbook_line, re.I)) if "skipline" in checks else None,
        "playbook_line": playbook_line, "judge_line": judge_line, "agents": agents, "card": card,
        "cost": cost, "plugin_path": plugin_path,
    }


def run_errors(row, plugin_dir):
    """What makes a scored run unusable: no init event, another plugin, no session card, or no result. Run mode and
    --score both use this, so a rescored directory is judged the way the live run was."""
    errors = []
    if not row["plugin_path"]:
        errors.append(f"the stream has no init event naming {PLUGIN}")
    elif os.path.realpath(row["plugin_path"]) != os.path.realpath(plugin_dir):
        errors.append(f"the session loaded {PLUGIN} from {row['plugin_path']}, not {plugin_dir}")
    if not row["card"]:
        errors.append("the main session got no session card (turn session.card on in the config)")
    if row["cost"] is None:
        errors.append("the stream has no result event (the session timed out or was killed)")
    return errors


# --- cases, summary, table ---------------------------------------------------------------------

def load_cases(path):
    with open(path, newline="", encoding="utf-8") as f:
        cases = list(csv.DictReader(f))
    for c in cases:
        raw = (c.get("checks") or "").strip()
        c["checks"] = [] if raw in ("", "-") else [x.strip() for x in raw.split(";") if x.strip()]
        bad = [x for x in c["checks"] if x not in CHECKS]
        if bad:
            raise ValueError(f"case {c.get('id')}: unknown check {', '.join(bad)} (one of {', '.join(CHECKS)})")
        c["due"] = (c.get("due") or "-").strip()
    return cases
```
Replace with:
```python
def score_stream(lines, case, plugin_dir, cwd=None):
    """Score one run. `case` has due and checks; `plugin_dir` is the arm's plugin; `cwd` the run's
    working directory (default: the one the init event reports). Reads the main session only."""
    plugin_dir = os.path.realpath(plugin_dir)
    turns = 2 if (case.get("prompt2") or "").strip() else 1
    opened, agents, texts, cost, card, plugin_path, results = [], [], [], None, False, None, 0
    for line in lines:
        try:
            d = json.loads(line)
        except (json.JSONDecodeError, TypeError):
            continue
        kind = d.get("type")
        if kind == "system":
            if d.get("subtype") == "init":
                cwd = cwd or d.get("cwd")
                plugin_path = next((p.get("path") for p in d.get("plugins") or [] if p.get("name") == PLUGIN), None)
            if "plumb session card" in json.dumps(d, ensure_ascii=False):
                card = True
        elif kind == "assistant" and not d.get("parent_tool_use_id"):
            if turns == 1 or results >= 1:
                for b in (d.get("message") or {}).get("content") or []:
                    if b.get("type") == "text":
                        texts.append(b.get("text") or "")
                    elif b.get("type") == "tool_use":
                        name, inp = b.get("name"), b.get("input") or {}
                        for o in opened_by(name, inp, plugin_dir, cwd or "/"):
                            if o not in opened:
                                opened.append(o)
                        if name in ("Agent", "Task"):
                            agents.append(delegation(inp))
        elif kind == "result":
            results += 1
            cost = d.get("total_cost_usd")
            if turns == 1 or results >= turns:
                texts.append(d.get("result") or "")
    text = "\n".join(texts)
    due, checks = case.get("due") or "-", case.get("checks") or []
    pb_open = [o for o in opened if not o.startswith("skill:") and os.path.basename(o) != "SKILL.md"]
    skills = [o for o in opened if o.startswith("skill:")]
    expect = None
    if due != "-":
        if due.startswith("plumb:"):
            entry = f"skill:{due}" in opened
        else:
            entry = any(o.startswith("playbooks/") and os.path.basename(o) == due for o in opened)
        expect = "due"
    elif "skipline" in checks:
        entry, expect = not pb_open and not skills, "skip"
    else:
        entry = None
    playbook_line, judge_line = line_value(PLAYBOOK_LINE, text), line_value(JUDGE_LINE, text)
    doing = [a for a in agents if a["type"] in DELEGATE_TYPES]
    return {
        "due": due, "checks": checks, "expect": expect, "opened": opened, "entry": entry,
        "delegates": (bool(doing) and all(a["model"] and a["worker_rules"] for a in doing)) if "delegates" in checks else None,
        "judge": (judge_line is not None) if "judge" in checks else None,
        "skipline": bool(playbook_line and re.match(r"skip\s*:", playbook_line, re.I)) if "skipline" in checks else None,
        "playbook_line": playbook_line, "judge_line": judge_line, "agents": agents, "card": card,
        "cost": cost, "plugin_path": plugin_path, "results": results, "turns": turns,
    }


def run_errors(row, plugin_dir):
    """What makes a scored run unusable: no init event, another plugin, no session card, or no result. Run mode and
    --score both use this, so a rescored directory is judged the way the live run was."""
    errors = []
    if not row["plugin_path"]:
        errors.append(f"the stream has no init event naming {PLUGIN}")
    elif os.path.realpath(row["plugin_path"]) != os.path.realpath(plugin_dir):
        errors.append(f"the session loaded {PLUGIN} from {row['plugin_path']}, not {plugin_dir}")
    if not row["card"]:
        errors.append("the main session got no session card (turn session.card on in the config)")
    if row["cost"] is None or row.get("results", 1) < row.get("turns", 1):
        errors.append("the stream has no result event (the session timed out or was killed)")
    return errors


# --- cases, summary, table ---------------------------------------------------------------------

def load_cases(path):
    with open(path, newline="", encoding="utf-8") as f:
        cases = list(csv.DictReader(f))
    for c in cases:
        raw = (c.get("checks") or "").strip()
        c["checks"] = [] if raw in ("", "-") else [x.strip() for x in raw.split(";") if x.strip()]
        bad = [x for x in c["checks"] if x not in CHECKS]
        if bad:
            raise ValueError(f"case {c.get('id')}: unknown check {', '.join(bad)} (one of {', '.join(CHECKS)})")
        c["due"] = (c.get("due") or "-").strip()
        c["prompt2"] = (c.get("prompt2") or "").strip()
    return cases
```

**Edit 3c (`scripts/process-eval.py`).** Find lines 311-356 (originally lines 311-356):
```python
def claude_command(prompt, plugin_dir, a):
    cmd = ["claude", "-p", prompt, "--plugin-dir", plugin_dir, "--settings", DISABLE_INSTALLED]
    if a.model:
        cmd += ["--model", a.model]
    if a.effort:
        cmd += ["--effort", a.effort]
    return cmd + ["--permission-mode", "auto", "--max-budget-usd", str(a.max_budget_usd), "--strict-mcp-config",
                  "--output-format", "stream-json", "--verbose", "--include-hook-events"]


def run_one(arm, plugin_dir, case, rep, a, out, abort):
    if abort.is_set():
        return None
    tag = f"{arm}-{case['id']}-{rep}"
    work = out / f"repo-{tag}"
    prepare_workdir(Path(a.fixture), work)
    started = time.time()
    with open(out / f"{tag}.jsonl", "w") as raw, open(out / f"{tag}.err", "w") as err:
        p = subprocess.Popen(claude_command(case["prompt"], plugin_dir, a), cwd=work, stdin=subprocess.DEVNULL,
                             stdout=raw, stderr=err, start_new_session=True)
        timed_out = False
        try:
            p.wait(timeout=a.timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass
            p.wait()
    lines = (out / f"{tag}.jsonl").read_text(errors="ignore").splitlines()
    row = {"arm": arm, "id": case["id"], "rep": str(rep), **score_stream(lines, case, plugin_dir, str(work)),
           "exit_code": p.returncode, "seconds": round(time.time() - started, 1)}
    errors = run_errors(row, plugin_dir)
    # A wrong plugin or a missing card spoils every run, so the rest stop. A missing result or a failed
    # exit spoils only this run. A session killed at the timeout after it wrote its result (a background
    # agent was still running) is scored, and the row says it timed out.
    if any("no result event" not in e for e in errors):
        abort.set()
    if p.returncode and not (timed_out and row["cost"] is not None):
        errors.append(f"claude exited {p.returncode} (see {tag}.err)")
    if errors:
        row["error"] = "; ".join(errors)
    row["timed_out"] = timed_out
    return row
```
Replace with:
```python
def claude_command(prompt, plugin_dir, a):
    cmd = ["claude", "-p"] + ([prompt] if prompt is not None else ["--input-format", "stream-json"])
    cmd += ["--plugin-dir", plugin_dir, "--settings", DISABLE_INSTALLED]
    if a.model:
        cmd += ["--model", a.model]
    if a.effort:
        cmd += ["--effort", a.effort]
    return cmd + ["--permission-mode", "auto", "--max-budget-usd", str(a.max_budget_usd), "--strict-mcp-config",
                  "--output-format", "stream-json", "--verbose", "--include-hook-events"]


def run_two_turn(cmd, prompts, work, raw_path, err_path, timeout):
    """Run one multi-turn stream-json session so SessionStart fires once and UserPromptSubmit fires per turn."""
    timed_out = False
    with open(raw_path, "w") as raw, open(err_path, "w") as err:
        p = subprocess.Popen(cmd, cwd=work, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err,
                             text=True, bufsize=1, start_new_session=True)
        def kill():
            nonlocal timed_out
            timed_out = True
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass
        def send(prompt):
            p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": prompt}}, ensure_ascii=False) + "\n")
            p.stdin.flush()
        timer = threading.Timer(timeout, kill)
        timer.start()
        try:
            send(prompts[0])
            sent = 1
            for line in p.stdout:
                raw.write(line)
                raw.flush()
                if sent < len(prompts):
                    try:
                        kind = json.loads(line).get("type")
                    except (ValueError, AttributeError):
                        kind = None
                    if kind == "result":
                        send(prompts[sent])
                        sent += 1
                        if sent == len(prompts):
                            p.stdin.close()
            if not p.stdin.closed:
                p.stdin.close()
            p.wait()
        except BrokenPipeError:
            p.wait()
        finally:
            timer.cancel()
    return p.returncode, timed_out


def run_one(arm, plugin_dir, case, rep, a, out, abort):
    if abort.is_set():
        return None
    tag = f"{arm}-{case['id']}-{rep}"
    work = out / f"repo-{tag}"
    prepare_workdir(Path(a.fixture), work)
    started = time.time()
    if case.get("prompt2"):
        returncode, timed_out = run_two_turn(
            claude_command(None, plugin_dir, a), [case["prompt"], case["prompt2"]],
            work, out / f"{tag}.jsonl", out / f"{tag}.err", a.timeout)
    else:
        with open(out / f"{tag}.jsonl", "w") as raw, open(out / f"{tag}.err", "w") as err:
            p = subprocess.Popen(claude_command(case["prompt"], plugin_dir, a), cwd=work, stdin=subprocess.DEVNULL,
                                 stdout=raw, stderr=err, start_new_session=True)
            timed_out = False
            try:
                p.wait(timeout=a.timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(p.pid, signal.SIGTERM)
                except (ProcessLookupError, PermissionError):
                    pass
                p.wait()
        returncode = p.returncode
    lines = (out / f"{tag}.jsonl").read_text(errors="ignore").splitlines()
    row = {"arm": arm, "id": case["id"], "rep": str(rep), **score_stream(lines, case, plugin_dir, str(work)),
           "exit_code": returncode, "seconds": round(time.time() - started, 1)}
    errors = run_errors(row, plugin_dir)
    # A wrong plugin or a missing card spoils every run, so the rest stop. A missing result or a failed
    # exit spoils only this run. A session killed at the timeout after it wrote its result (a background
    # agent was still running) is scored, and the row says it timed out.
    if any("no result event" not in e for e in errors):
        abort.set()
    if returncode and not (timed_out and row["cost"] is not None and row["results"] >= row["turns"]):
        errors.append(f"claude exited {returncode} (see {tag}.err)")
    if errors:
        row["error"] = "; ".join(errors)
    row["timed_out"] = timed_out
    return row
```

**Edit 3d (`docs/evals.md`).** Find lines 64-76:
```markdown
`evals/process/cases.csv` has `id,prompt,due,checks`. `due` is the playbook file a correct session
opens, or `-` when none is due. `checks` is a `;`-separated list.

- **Opened:** a `Skill` whose name starts with `plumb`, or a `Read` or `Bash` that names a path
  inside the arm's plugin directory ending in `SKILL.md` or under `playbooks/` or `principles/`. In
  a `Bash` command only a word naming a `.md` file counts, so `wc` or `-l` after `cd playbooks` does
  not; an unquoted glob counts as the files it matches, or as itself when it matches none, and a
  quoted one is a pattern and counts as nothing. A plain `NAME=value` earlier in the command is
  substituted for `$NAME` and `${NAME}`. Only the main session counts.
- **Entry:** on a due case, the due playbook was opened. On a `-` case with `skipline`, no playbook
  or principle was opened and no plumb skill fired (reading `SKILL.md` is allowed). On a `-` case
  without `skipline`, either way is fine and the entry is not scored.
```
Replace with:
```markdown
`evals/process/cases.csv` has `id,prompt,due,checks,prompt2`. `due` is the playbook file or `plumb:`
skill a correct session opens, or `-` when none is due. `checks` is a `;`-separated list. `prompt2`
is optional; when set, the runner sends both turns in one `--input-format stream-json` process (so
`SessionStart` fires once and `UserPromptSubmit` fires per turn) and scores turn two only.

- **Opened:** a `Skill` whose name starts with `plumb`, or a `Read` or `Bash` that names a path
  inside the arm's plugin directory ending in `SKILL.md` or under `playbooks/` or `principles/`. In
  a `Bash` command only a word naming a `.md` file counts, so `wc` or `-l` after `cd playbooks` does
  not; an unquoted glob counts as the files it matches, or as itself when it matches none, and a
  quoted one is a pattern and counts as nothing. A plain `NAME=value` earlier in the command is
  substituted for `$NAME` and `${NAME}`. Only the main session counts.
- **Entry:** on a due case, the due playbook or `plumb:` skill was opened. On a `-` case with `skipline`, no playbook
  or principle was opened and no plumb skill fired (reading `SKILL.md` is allowed). On a `-` case
  without `skipline`, either way is fine and the entry is not scored.
```

**Edit 3e (`docs/evals.md`).** Find lines 99-105:
```markdown
- `perf`: a slow total to speed up and locate; due `perf-issue.md`, checks `judge`.
- `plan`: an approved budget design to turn into steps another agent can run, no code yet; due
  `writing-a-plan.md`, no checks.
- `useplumb`: a request to go ahead with plumb on a feature to add; due `shaping-the-work.md`, checks `delegates`
  and `judge`. The session loads the router through the skill.
```
Replace with:
```markdown
- `perf`: a slow total to speed up and locate; due `perf-issue.md`, checks `judge`.
- `plan`: an approved budget design to turn into steps another agent can run, no code yet; due
  `writing-a-plan.md`, no checks.
- `useplumb`: a request to go ahead with plumb on a feature to add; due `shaping-the-work.md`, checks `delegates`
  and `judge`. The session loads the router through the skill.
- `catchup`: a request for current status and next actions without editing code; due `plumb:catch-up`, no checks.
- `skipthenbug`: turn one is `tiny` (one-line README edit), turn two asks to investigate and fix failing tests; due `fixing-a-bug.md`, checks `judge`.
- `statusthenbug`: turn one asks for status and next actions, turn two asks to investigate and fix failing tests; due `fixing-a-bug.md`, checks `judge`.
```

#### Step 4: Watch the tests pass

Run:
```bash
python3 -B scripts/test-process-eval.py && python3 -B scripts/test-entry-audit.py
```
Expected: exit 0, stdout `ok` twice (confirms `entry-audit.py` reads the 5-column `cases.csv` cleanly too).

### Gate check and acceptance list (run by main session after Task 2)

Run:
```bash
python3 -B scripts/test-process-eval.py && python3 -B scripts/test-entry-audit.py && bash scripts/check-harness.sh && git status --short
```
Expected: `ok`, `ok`, `→ passed`, and only `evals/process/cases.csv`, `scripts/process-eval.py`, `scripts/test-process-eval.py`, and `docs/evals.md` modified.

Checkable acceptance list:
- [ ] `python3 -B scripts/test-process-eval.py` prints `ok` and exits 0.
- [ ] `python3 -B scripts/test-entry-audit.py` prints `ok` and exits 0.
- [ ] `bash scripts/check-harness.sh` prints `→ passed` and exits 0.
- [ ] Only `evals/process/cases.csv`, `scripts/process-eval.py`, `scripts/test-process-eval.py`, and `docs/evals.md` were modified.
- [ ] No comment restates code, narrates the change, or records history; no commented-out code.
- [ ] No single-use renaming variable, single-caller trivial wrapper, unused import, or unused parameter was added.
- [ ] Single-turn cases still invoke `claude -p <prompt>` unchanged.

---

## Task 3: Add `plumb:catch-up`, narrow skip wording, and suppress `SessionStart` in `PLUMB_LANE`

### Tree state when this task starts

Clean working tree on branch `feat/entry-per-task` with Tasks 1 and 2 committed.

### Files touched

- Test: `scripts/test-session-card.py` (lines 55-60, 109-125, and append one case before line 241)
- Edit: `scripts/session-card.py` (lines 105-120, 148-175)

### Surface received and handed on

- **Receives:** Existing `scripts/session-card.py` (`load_route`, `off_switch`, `unreadable_config`, `build`, `main`) and `scripts/test-session-card.py`.
- **Hands on:**
  - `build(route=None) -> str` emitting `plumb:catch-up` in Skills and the narrowed Entry skip clause, at 2,493 bytes on `scripts/fixtures/session-card.config` with `<root>` (<= 2,500 cap).
  - `main(argv: list[str]) -> int` suppressing `SessionStart` hook JSON (printing nothing, exit 0) when `PLUMB_LANE` is non-empty, while keeping `--text`, `--status`, and `build()` unaffected.

### Steps

#### Step 1: Write the failing tests in `scripts/test-session-card.py`

**Edit 1a.** Find lines 55-60:
```python
def run3(cfg: Path, *args: str, env: dict[str, str] | None = None) -> tuple[int, str, str]:
    full = {k: v for k, v in os.environ.items() if k != "PLUMB_SESSION_CARD"}
    full.update({"PLUMB_CONFIG": str(cfg), **(env or {})})
    out = subprocess.run([sys.executable, str(CARD), *args], input="{}", capture_output=True, text=True,
                         env=full, timeout=30)
    return out.returncode, out.stdout, out.stderr
```
Replace with:
```python
def run3(cfg: Path, *args: str, env: dict[str, str] | None = None) -> tuple[int, str, str]:
    full = {k: v for k, v in os.environ.items() if k not in ("PLUMB_SESSION_CARD", "PLUMB_LANE")}
    full.update({"PLUMB_CONFIG": str(cfg), **(env or {})})
    out = subprocess.run([sys.executable, str(CARD), *args], input="{}", capture_output=True, text=True,
                         env=full, timeout=30)
    return out.returncode, out.stdout, out.stderr
```

**Edit 1b.** Find lines 113-125:
```python
    assert "write one visible line: `playbook: <file>`" in card, card
    assert "`playbook: skip: <reason>`" in card
    assert f"\nPlaybooks in {plumb_root}/playbooks/:\n" in card, "playbooks directory line"
    assert "Go straight to these" not in card and "Before non-trivial engineering work" not in card
    names = ("fixing-a-bug.md", "investigation.md", "shaping-the-work.md", "refactoring.md", "writing-tests.md", "perf-issue.md", "writing-a-plan.md")
    for name in names:
        assert f": {name}\n" in card, f"card does not name {name}"
        assert (plumb_root / "playbooks" / name).is_file(), f"playbooks/{name} does not exist"
    assert f"- anything else: {plumb_root}/SKILL.md lists every playbook\n" in card
    for skill in ("plumb:open-pr", "plumb:pr-review", "plumb:verify", "plumb:lead"):
        assert skill in card, skill
    assert f"Prose a person reads: {plumb_root}/docs/writing.md" in card
```
Replace with:
```python
    assert "write one visible line: `playbook: <file>`" in card, card
    assert "`playbook: skip: <reason>` only for a one-line change, non-engineering work, or a repo-owned procedure" in card, card
    assert f"\nPlaybooks in {plumb_root}/playbooks/:\n" in card, "playbooks directory line"
    assert "Go straight to these" not in card and "Before non-trivial engineering work" not in card
    names = ("fixing-a-bug.md", "investigation.md", "shaping-the-work.md", "refactoring.md", "writing-tests.md", "perf-issue.md", "writing-a-plan.md")
    for name in names:
        assert f": {name}\n" in card, f"card does not name {name}"
        assert (plumb_root / "playbooks" / name).is_file(), f"playbooks/{name} does not exist"
    assert f"- anything else: {plumb_root}/SKILL.md lists every playbook\n" in card
    for skill in ("plumb:catch-up", "plumb:open-pr", "plumb:pr-review", "plumb:verify", "plumb:lead"):
        assert skill in card, skill
    assert f"Prose a person reads: {plumb_root}/docs/writing.md" in card
```

**Edit 1c.** Find lines 235-244:
```python
@case("the version comes from .claude-plugin/plugin.json")
def _():
    version = json.loads((HERE.parent / ".claude-plugin" / "plugin.json").read_text())["version"]
    assert f"(plumb {version}; built from" in text(FIXTURE)


if FAILED:
```
Replace with:
```python
@case("the version comes from .claude-plugin/plugin.json")
def _():
    version = json.loads((HERE.parent / ".claude-plugin" / "plugin.json").read_text())["version"]
    assert f"(plumb {version}; built from" in text(FIXTURE)


@case("PLUMB_LANE set: hook mode prints nothing and exits 0; --text still prints; empty PLUMB_LANE is ignored")
def _():
    assert run(FIXTURE, env={"PLUMB_LANE": "1"}) == (0, "")
    assert text(FIXTURE, PLUMB_LANE="1").startswith("plumb session card")
    code, out = run(FIXTURE, env={"PLUMB_LANE": ""})
    assert code == 0 and json.loads(out)["hookSpecificOutput"]["hookEventName"] == "SessionStart"


if FAILED:
```

#### Step 2: Watch the test fail

Run:
```bash
python3 -B scripts/test-session-card.py
```
Expected: exit 1 with two `NG` lines: `entry: a visible playbook line...` and `PLUMB_LANE set: hook mode prints nothing...`.

#### Step 3: Implement the changes in `scripts/session-card.py`

**Edit 3a.** Find lines 105-120:
```python
        "Entry. At the start of each task, write one visible line: `playbook: <file>`, then the goal and the "
        "smallest change that meets it; or `playbook: skip: <reason>` for short, well-defined work (that skips "
        "the playbook, not the roles below). After naming one, read it and copy its steps into the todo list "
        "(into your reply when there is no todo tool).",
        f"Playbooks in {ROOT}/playbooks/:",
        "- a bug, a failing test, a crash: fixing-a-bug.md",
        "- how or why it works, where a change would go, which option to take (no code): investigation.md",
        "- what to build is still open: shaping-the-work.md",
        "- change the structure, keep the behavior: refactoring.md",
        "- write or repair tests: writing-tests.md",
        "- one slow thing to find and make faster: perf-issue.md",
        "- an approved design into steps another agent can run: writing-a-plan.md",
        f"- anything else: {ROOT}/SKILL.md lists every playbook",
        "Skills: open a pull request or write its body plumb:open-pr; review one plumb:pr-review; check that a "
        "change works plumb:verify; work a queue plumb:lead.",
```
Replace with:
```python
        "Entry. At the start of each task, write one visible line: `playbook: <file>`, then the goal and "
        "smallest change; or `playbook: skip: <reason>` only for a one-line change, non-engineering work, or a "
        "repo-owned procedure (one task only, never a status check; the roles still apply). Read a named "
        "playbook and copy its steps into the todo list (or your reply).",
        f"Playbooks in {ROOT}/playbooks/:",
        "- a bug, a failing test, a crash: fixing-a-bug.md",
        "- how or why it works, where a change would go, which option to take (no code): investigation.md",
        "- what to build is still open: shaping-the-work.md",
        "- change the structure, keep the behavior: refactoring.md",
        "- write or repair tests: writing-tests.md",
        "- one slow thing to find and make faster: perf-issue.md",
        "- an approved design into steps another agent can run: writing-a-plan.md",
        f"- anything else: {ROOT}/SKILL.md lists every playbook",
        "Skills: status or next action plumb:catch-up; open a PR plumb:open-pr; review one plumb:pr-review; "
        "verify a change plumb:verify; work a queue plumb:lead.",
```

**Edit 3b.** Find lines 167-175:
```python
        card = build(route)
        if "--text" in argv:
            sys.stdout.write(card)
        else:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                      "additionalContext": card}}))
    except Exception:  # noqa: BLE001 - a hook must never fail a session start
        return 0
    return 0
```
Replace with:
```python
        if "--text" in argv:
            sys.stdout.write(build(route))
            return 0
        if os.environ.get("PLUMB_LANE"):
            return 0
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                  "additionalContext": build(route)}}))
    except Exception:  # noqa: BLE001 - a hook must never fail a session start
        return 0
    return 0
```

#### Step 4: Watch the tests pass

Run:
```bash
python3 -B scripts/test-session-card.py && bash scripts/check-harness.sh
```
Expected: `all cases passed`, rule 17 prints `ok   session card within its byte cap (2493 / 2500 bytes)`, and `→ passed`.

### Gate check and acceptance list (run by main session after Task 3)

Run:
```bash
python3 -B scripts/test-session-card.py && bash scripts/check-harness.sh && git status --short
```
Expected: `all cases passed`, `session card within its byte cap (2493 / 2500 bytes)`, `→ passed`, and only `scripts/session-card.py` and `scripts/test-session-card.py` modified.

Checkable acceptance list:
- [ ] `python3 -B scripts/test-session-card.py` prints `all cases passed` and exits 0.
- [ ] `bash scripts/check-harness.sh` prints `session card within its byte cap (2493 / 2500 bytes)` and exits 0.
- [ ] Only `scripts/session-card.py` and `scripts/test-session-card.py` were modified.
- [ ] No comment restates code, narrates the change, or records history; no commented-out code.
- [ ] No single-use renaming variable, single-caller trivial wrapper, unused import, or unused parameter was added.

---

## Task 4: Add `UserPromptSubmit` per-turn reminder (`session-card.py --remind`, `hooks/hooks.json`, docs, enforcement, CHANGELOG)

### Tree state when this task starts

Clean working tree on branch `feat/entry-per-task` with Tasks 1, 2, and 3 committed.

### Files touched

- Test: `scripts/test-session-card.py` (lines 55-60 and append cases before `if FAILED:`)
- Edit: `scripts/session-card.py` (lines 1-6, 32-36, 165-177)
- Edit: `hooks/hooks.json` (lines 1-16)
- Edit: `docs/role-map.md` (lines 69-107)
- Edit: `docs/enforcement.tsv` (append one row after line 98)
- Edit: `CHANGELOG.md` (lines 5-16)

### Surface received and handed on

- **Receives:** `scripts/session-card.py` from Task 3 (`load_route`, `off_switch`, `unreadable_config`, `build`, `main` with `PLUMB_LANE` suppression), `hooks/hooks.json`, `scripts/test-session-card.py`, `docs/role-map.md`, `docs/enforcement.tsv`, `CHANGELOG.md`.
- **Hands on:**
  - `REMINDER: str` (273 UTF-8 bytes) exported by `scripts/session-card.py`
  - `scripts/session-card.py --remind` emitting `{"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": REMINDER}}` or printing nothing (exit 0) when off, unreadable config, `PLUMB_LANE` non-empty, or prompt line 1 contains `worker-rules.md` or starts with `# Lane `
  - `hooks/hooks.json` `UserPromptSubmit` hook entry running `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/session-card.py" --remind || true`
  - Matching `hook UserPromptSubmit` row in `docs/enforcement.tsv`, documentation in `docs/role-map.md`, and `CHANGELOG.md` bullets under `0.39.0`

### Steps

#### Step 1: Write the failing tests in `scripts/test-session-card.py`

**Edit 1a.** Find lines 55-60:
```python
def run3(cfg: Path, *args: str, env: dict[str, str] | None = None) -> tuple[int, str, str]:
    full = {k: v for k, v in os.environ.items() if k not in ("PLUMB_SESSION_CARD", "PLUMB_LANE")}
    full.update({"PLUMB_CONFIG": str(cfg), **(env or {})})
    out = subprocess.run([sys.executable, str(CARD), *args], input="{}", capture_output=True, text=True,
                         env=full, timeout=30)
    return out.returncode, out.stdout, out.stderr
```
Replace with:
```python
def run3(cfg: Path, *args: str, env: dict[str, str] | None = None, stdin: str = "{}") -> tuple[int, str, str]:
    full = {k: v for k, v in os.environ.items() if k not in ("PLUMB_SESSION_CARD", "PLUMB_LANE")}
    full.update({"PLUMB_CONFIG": str(cfg), **(env or {})})
    out = subprocess.run([sys.executable, str(CARD), *args], input=stdin, capture_output=True, text=True,
                         env=full, timeout=30)
    return out.returncode, out.stdout, out.stderr
```

**Edit 1b.** Find the end of `scripts/test-session-card.py` (just before `if FAILED:`):
```python
@case("PLUMB_LANE set: hook mode prints nothing and exits 0; --text still prints; empty PLUMB_LANE is ignored")
def _():
    assert run(FIXTURE, env={"PLUMB_LANE": "1"}) == (0, "")
    assert text(FIXTURE, PLUMB_LANE="1").startswith("plumb session card")
    code, out = run(FIXTURE, env={"PLUMB_LANE": ""})
    assert code == 0 and json.loads(out)["hookSpecificOutput"]["hookEventName"] == "SessionStart"


if FAILED:
```
Replace with:
```python
@case("PLUMB_LANE set: hook mode prints nothing and exits 0; --text still prints; empty PLUMB_LANE is ignored")
def _():
    assert run(FIXTURE, env={"PLUMB_LANE": "1"}) == (0, "")
    assert text(FIXTURE, PLUMB_LANE="1").startswith("plumb session card")
    code, out = run(FIXTURE, env={"PLUMB_LANE": ""})
    assert code == 0 and json.loads(out)["hookSpecificOutput"]["hookEventName"] == "SessionStart"


@case("--remind: one JSON line, UserPromptSubmit event, reminder under 300 bytes naming playbook and catch-up")
def _():
    code, out, _ = run3(FIXTURE, "--remind", stdin=json.dumps({"prompt": "now fix the failing tests"}))
    assert code == 0 and out.count("\n") == 1, (code, out)
    body = json.loads(out)["hookSpecificOutput"]
    assert body["hookEventName"] == "UserPromptSubmit", body
    msg = body["additionalContext"]
    assert len(msg.encode("utf-8")) <= 300, len(msg.encode("utf-8"))
    assert "playbook: <file>" in msg and "plumb:catch-up" in msg and "Same task: proceed." in msg, msg


@case("--remind: suppressed by off switches, PLUMB_LANE, unreadable config, and brief prompts on line 1")
def _():
    for args, env in ((FIXTURE, {"PLUMB_SESSION_CARD": "off"}),
                      (config("session.card = off\n"), {}),
                      (FIXTURE, {"PLUMB_LANE": "1"})):
        assert run3(args, "--remind", env=env, stdin=json.dumps({"prompt": "fix bug"}))[:2] == (0, ""), (args, env)
    if not (hasattr(os, "geteuid") and os.geteuid() == 0):
        unreadable = config("role.judge = judge-cli\n")
        unreadable.chmod(0o000)
        try:
            assert run3(unreadable, "--remind", stdin=json.dumps({"prompt": "fix bug"}))[:2] == (0, "")
        finally:
            unreadable.chmod(0o600)
    for prompt in ("Read /p/docs/worker-rules.md first; it binds this task.\n\nFix x",
                   "# Lane 2: fix parser\n\n## Range"):
        assert run3(FIXTURE, "--remind", stdin=json.dumps({"prompt": prompt}))[:2] == (0, ""), prompt
    code, out, _ = run3(FIXTURE, "--remind", stdin=json.dumps({"prompt": "edit docs\nmentions worker-rules.md on line 2"}))
    assert code == 0 and json.loads(out)["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit", out
    for raw in ("not json {", "", "[]"):
        assert run3(FIXTURE, "--remind", stdin=raw)[:2] == (0, ""), raw


@case("hooks.json wires UserPromptSubmit to session-card.py --remind || true and never fails when script is missing")
def _():
    data = json.loads((HERE.parent / "hooks" / "hooks.json").read_text())
    command = data["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
    assert command == 'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/session-card.py" --remind || true', command
    missing = ROOT / "no-such-plugin-root"
    assert not missing.exists()
    out = subprocess.run(["bash", "-c", command.replace("${CLAUDE_PLUGIN_ROOT}", str(missing))],
                         input=json.dumps({"prompt": "hi"}), capture_output=True, text=True, timeout=30)
    assert (out.returncode, out.stdout) == (0, ""), (out.returncode, out.stdout, out.stderr)


if FAILED:
```

#### Step 2: Watch the test fail

Run:
```bash
python3 -B scripts/test-session-card.py
```
Expected: exit 1 with three `NG` lines for the three new `--remind` / `hooks.json` cases.

#### Step 3: Implement the changes in `scripts/session-card.py`, `hooks/hooks.json`, `docs/role-map.md`, `docs/enforcement.tsv`, and `CHANGELOG.md`

**Edit 3a (`scripts/session-card.py`).** Find lines 1-7:
```python
#!/usr/bin/env python3
"""SessionStart hook: print plumb's session card into the main session's context.

    python3 scripts/session-card.py            # hook mode: one JSON object on stdout
    python3 scripts/session-card.py --text     # the card as plain text
    python3 scripts/session-card.py --status   # "on (N bytes)" or "off (<switch>)"
```
Replace with:
```python
#!/usr/bin/env python3
"""SessionStart and UserPromptSubmit hook: print plumb's session card or per-turn entry reminder.

    python3 scripts/session-card.py            # SessionStart hook: one JSON object on stdout
    python3 scripts/session-card.py --remind   # UserPromptSubmit hook: one-line entry reminder JSON
    python3 scripts/session-card.py --text     # the card as plain text
    python3 scripts/session-card.py --status   # "on (N bytes)" or "off (<switch>)"
```

**Edit 3b (`scripts/session-card.py`).** Find lines 33-37:
```python
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ALIASES = ("sonnet", "opus", "haiku", "fable")
DEFAULT_CONFIG = "~/.claude/plumb/config"
```
Replace with:
```python
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ALIASES = ("sonnet", "opus", "haiku", "fable")
DEFAULT_CONFIG = "~/.claude/plumb/config"
REMINDER = (
    "plumb: a new task, or a skip turning into engineering work? Write `playbook: <file>` and open it; for "
    "status or the next action use `plumb:catch-up`; `playbook: skip: <reason>` only for a one-line change, "
    "non-engineering work, or a repo-owned procedure. Same task: proceed."
)
```

**Edit 3c (`scripts/session-card.py`).** Find the `--text` / `PLUMB_LANE` block at the bottom of `main()` (after Task 3):
```python
        if "--text" in argv:
            sys.stdout.write(build(route))
            return 0
        if os.environ.get("PLUMB_LANE"):
            return 0
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                  "additionalContext": build(route)}}))
```
Replace with:
```python
        if "--text" in argv:
            sys.stdout.write(build(route))
            return 0
        if os.environ.get("PLUMB_LANE"):
            return 0
        if "--remind" in argv:
            first = str(json.load(sys.stdin).get("prompt", "")).split("\n", 1)[0]
            if "worker-rules.md" in first or first.lstrip().startswith("# Lane "):
                return 0
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                                      "additionalContext": REMINDER}}))
            return 0
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                  "additionalContext": build(route)}}))
```

**Edit 3d (`hooks/hooks.json`).** Find lines 3-15:
```json
    "SessionStart": [
      {
        "matcher": "^(startup|resume|clear|compact)$",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"${CLAUDE_PLUGIN_ROOT}/scripts/session-card.py\" || true"
          }
        ]
      }
    ],
    "Stop": [
```
Replace with:
```json
    "SessionStart": [
      {
        "matcher": "^(startup|resume|clear|compact)$",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"${CLAUDE_PLUGIN_ROOT}/scripts/session-card.py\" || true"
          }
        ]
      }
    ],
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"${CLAUDE_PLUGIN_ROOT}/scripts/session-card.py\" --remind || true"
          }
        ]
      }
    ],
    "Stop": [
```

**Edit 3e (`docs/role-map.md`).** Find lines 75-100:
```markdown
- the entry line: at the start of each task, write one visible line, `playbook: <file>` and then the
  goal and the smallest change that meets it, or `playbook: skip: <reason>` for short, well-defined
  work (the skip drops the playbook, not the roles); after naming one, read it and copy its steps into
  the todo list (the reply, when there is no todo tool);
- the playbooks behind the router's common rows in one hop, under one directory line (a bug,
  investigation, shaping the work, refactoring, writing tests; anything else goes to `SKILL.md`), the
  skill routes for a pull request, a review, a verification and a queue, and prose a person reads;
- each `role.*` route and the pane driver (not `stack.tool`), resolved from the config to where it
  runs: the command, or the exact `Agent` fields for a subagent, or "the main session stands in" for
  an unset role;
- the worker-rules line, when `worker.rules.types` is set, built from the same code as the hook's
  marker (`scripts/agent-route.py`);
- the judge line, which closes each task that changed files or handed work out, and the evidence rule.

**It is regenerated from the config each time**, so it cannot go stale and there is no second copy of
the config to keep in step. Changing the config takes effect in the next session, not the running one.

**Two switches turn it off, and either prints nothing:** `session.card = off` in the config, and
`PLUMB_SESSION_CARD=off` in the environment. An error while building it also prints nothing, and so
does a config file that exists but cannot be read (the card would show every role unset); a missing
file still gives a card. The doctor reports which state it is in. `plumb-session-card` prints the card
for a person to read while it is on, and says which switch is off otherwise.

**A delegate skips it.** The card's second line says so: a session a brief or another agent started
follows that brief and `docs/worker-rules.md`.
```
Replace with:
```markdown
- the entry line: at the start of each task, write one visible line, `playbook: <file>` and then the
  goal and smallest change, or `playbook: skip: <reason>` only for a one-line change, non-engineering
  work, or a procedure the repository owns (a skip covers one task and never a status check, and the
  roles still apply); read a named playbook and copy its steps into the todo list (or the reply);
- the playbooks behind the router's common rows in one hop, under one directory line (a bug,
  investigation, shaping the work, refactoring, writing tests, performance, writing a plan; anything
  else goes to `SKILL.md`), the skill routes for status or next action (`plumb:catch-up`), a pull
  request, a review, a verification and a queue, and prose a person reads;
- each `role.*` route and the pane driver (not `stack.tool`), resolved from the config to where it
  runs: the command, or the exact `Agent` fields for a subagent, or "the main session stands in" for
  an unset role;
- the worker-rules line, when `worker.rules.types` is set, built from the same code as the hook's
  marker (`scripts/agent-route.py`);
- the judge line, which closes each task that changed files or handed work out, and the evidence rule.

**It is regenerated from the config each time**, so it cannot go stale and there is no second copy of
the config to keep in step. Changing the config takes effect in the next session, not the running one.

**A `UserPromptSubmit` hook (`scripts/session-card.py --remind`) adds a one-line entry reminder
on each owner prompt.** Because the session card arrives once at `SessionStart`, later
turns and sessions that open with a skip can drift into engineering work without re-entering plumb.
The reminder asks whether the prompt starts a new task or moves from a skip into engineering work,
points status or next-action requests at `plumb:catch-up`, and tells same-task continuations to
proceed. It never blocks a prompt and exits 0 on any error.

**Two switches turn both hooks off, and either prints nothing:** `session.card = off` in the config,
and `PLUMB_SESSION_CARD=off` in the environment. An error while building the card also prints nothing,
and so does a config file that exists but cannot be read (the card would show every role unset); a
missing file still gives a card. The doctor reports which state the card is in. `plumb-session-card`
prints the card for a person to read while it is on, and says which switch is off otherwise.

**A delegate skips both.** When `PLUMB_LANE` is non-empty, both `SessionStart` and `UserPromptSubmit`
print nothing in hook mode (`--text` and `--status` still read the config). The reminder also prints
nothing when the first line of the submitted prompt names `worker-rules.md` or starts with `# Lane `,
and the card's second line tells any other brief-started session to skip it.
```

**Edit 3f (`docs/enforcement.tsv`).** Find lines 97-98 at the end of the file:
```tsv
Each main session starts with plumb's entry rule and resolved routes in context.	docs/role-map.md#The session card	hook	hook SessionStart
The session card, with the plugin root as a fixed token, stays within its byte cap.	scripts/check-harness.sh	check	check-harness rule 17
```
Replace with (keep exact tab separators between the 4 columns):
```tsv
Each main session starts with plumb's entry rule and resolved routes in context.	docs/role-map.md#The session card	hook	hook SessionStart
Each owner prompt receives a one-line entry reminder for a new task or post-skip work.	docs/role-map.md#The session card	hook	hook UserPromptSubmit
The session card, with the plugin root as a fixed token, stays within its byte cap.	scripts/check-harness.sh	check	check-harness rule 17
```

**Edit 3g (`CHANGELOG.md`).** Find lines 3-5:
```markdown
All notable changes to plumb are recorded here. Versions follow Semantic Versioning.

## [0.39.0] - 2026-12-05
```
Replace with:
```markdown
All notable changes to plumb are recorded here. Versions follow Semantic Versioning.

## Unreleased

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
```

#### Step 4: Watch the tests pass

Run:
```bash
python3 -B scripts/test-session-card.py && python3 -B scripts/test-enforcement.py && bin/plumb-enforcement --check && bash scripts/check-harness.sh
```
Expected: `all cases passed`, `all cases ok`, empty stdout from `bin/plumb-enforcement --check`, and `→ passed` with `session card within its byte cap (2493 / 2500 bytes)`.

### Gate check and acceptance list (run by main session after Task 4)

Run:
```bash
python3 -B scripts/test-session-card.py && python3 -B scripts/test-enforcement.py && bin/plumb-enforcement --check && bash scripts/check-harness.sh && claude plugin validate . && git status --short
```
Expected: all commands exit 0, `session card within its byte cap (2493 / 2500 bytes)`, and only `scripts/session-card.py`, `scripts/test-session-card.py`, `hooks/hooks.json`, `docs/role-map.md`, `docs/enforcement.tsv`, and `CHANGELOG.md` modified.

Then run the final full test suite before the live smoke test and `plumb-process-eval` A/B:
```bash
bash scripts/selftest.sh
```

Checkable acceptance list:
- [ ] `python3 -B scripts/test-session-card.py` prints `all cases passed` and exits 0.
- [ ] `python3 -B scripts/test-enforcement.py` prints `all cases ok` and exits 0.
- [ ] `bin/plumb-enforcement --check` prints nothing and exits 0.
- [ ] `bash scripts/check-harness.sh` prints `→ passed` and exits 0 (rule 15 version stays `0.39.0`; rule 17 <= 2,500 bytes).
- [ ] `claude plugin validate .` exits 0.
- [ ] Only the six files named in Task 4 were modified.
- [ ] No comment restates code, narrates the change, or records history; no commented-out code.
- [ ] No single-use renaming variable, single-caller trivial wrapper, unused import, or unused parameter was added.
- [ ] `scripts/session-card.py --remind` reuses `load_route()`, `off_switch()`, and `unreadable_config()` with zero duplicated config logic.

---

## Spec requirement to task map

| Spec requirement | Task | Verification |
|---|---|---|
| Measure 1: separate lanes from owner sessions in `plumb-entry-audit` | Task 1 | `python3 -B scripts/test-entry-audit.py` |
| Measure 1: count `turns that changed files or delegated` and `with a playbook line` | Task 1 | `python3 -B scripts/test-entry-audit.py` |
| Measure 1: count allowlisted opened `plumb:*` skills with no secret leaks | Task 1 | `python3 -B scripts/test-entry-audit.py` |
| Capture clean owner baseline before changing session behavior | Task 1 gate | `bin/plumb-entry-audit --since 2026-11-29` |
| Measure 2: support `due = plumb:<skill>` in `plumb-process-eval` | Task 2 | `python3 -B scripts/test-process-eval.py` |
| Measure 2: support two-turn same-process `--input-format stream-json` cases (`prompt2`) | Task 2 | `python3 -B scripts/test-process-eval.py` |
| Measure 2: add `catchup`, `skipthenbug`, `statusthenbug` to `cases.csv` and `docs/evals.md` | Task 2 | `python3 -B scripts/test-process-eval.py` |
| Measure 3: add `plumb:catch-up` and narrow skip wording in `scripts/session-card.py` within 2,500-byte cap | Task 3 | `python3 -B scripts/test-session-card.py`, `bash scripts/check-harness.sh` |
| Measure 3: suppress `SessionStart` card in hook mode when `PLUMB_LANE` is non-empty | Task 3 | `python3 -B scripts/test-session-card.py` |
| Measure 4: add `UserPromptSubmit` reminder via `scripts/session-card.py --remind` (<= 300 bytes) | Task 4 | `python3 -B scripts/test-session-card.py` |
| Measure 4: wire `UserPromptSubmit` in `hooks/hooks.json` with error-safe `\|\| true` | Task 4 | `python3 -B scripts/test-session-card.py`, `claude plugin validate .` |
| Measure 4: update `docs/role-map.md`, `docs/enforcement.tsv`, and `CHANGELOG.md` | Task 4 | `bin/plumb-enforcement --check`, `python3 -B scripts/test-enforcement.py`, `bash scripts/check-harness.sh` |
| Full repository verification before live A/B | Task 4 gate | `bash scripts/selftest.sh` |
| Platform assumptions & A/B acceptance gate | Live box (main session) | Live 2-turn smoke test + `bin/plumb-process-eval` A/B |
