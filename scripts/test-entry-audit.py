#!/usr/bin/env python3
"""Regression suite for entry-audit.py on synthetic transcripts in a temporary directory: every table row,
the eval-prompt skip, the sidechain skip, version detection, --json, and that no prompt text, assistant
text (a judge line's included) or path outside the plugin reaches stdout. Reads no real transcript."""
import csv, json, os, re, runpy, subprocess, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent
script = str(here / "entry-audit.py")
wrapper = str(root / "bin" / "plumb-entry-audit")

PROMPT_SECRET = "UNIQUE-PROMPT-7f3a9c"
ASSISTANT_SECRET = "UNIQUE-ASSISTANT-5c1d2e"
PATH_SECRET = "/Users/secret-user/private-notes"
NAME_SECRET = "secret-xyz-plan"
JUDGE_SECRET = "UNIQUE-JUDGE-8e4b6a"
with open(root / "evals/process/cases.csv", newline="", encoding="utf-8") as f:
    EVAL_PROMPT = next(csv.DictReader(f))["prompt"]

work = Path(tempfile.mkdtemp(prefix="entry-audit-test-")).resolve()
cache = work / "home/.claude-accounts/alt/plugins/cache/plumb/plumb"
for v in ("0.33.0", "0.35.0"):
    (cache / v / "playbooks").mkdir(parents=True)
    (cache / v / "playbooks/fixing-a-bug.md").write_text("x")
IN_PERIOD, BEFORE = "2026-11-25T12:00:00.000Z", "2026-11-10T12:00:00.000Z"


def rec(kind, ts=IN_PERIOD, side=False, **kw):
    d = {"type": kind, "timestamp": ts, "isSidechain": side, "cwd": str(work)}
    d.update(kw)
    return d


def human(text, **kw):
    return rec("user", message={"role": "user", "content": text}, **kw)


def say(text, **kw):
    return rec("assistant", message={"role": "assistant", "content": [{"type": "text", "text": text}]}, **kw)


def tool(name, inp, **kw):
    return rec("assistant", message={"role": "assistant", "content": [{"type": "tool_use", "name": name, "input": inp}]}, **kw)


def card_hook(version, ts=IN_PERIOD):
    return rec("attachment", ts=ts, attachment={"type": "hook_success", "hookEvent": "SessionStart",
               "stdout": f"plumb session card (plumb {version}; built from the config)\nentry: ..."})


def card_system(version):
    return rec("system", subtype="hook_response", output=f"plumb session card (plumb {version}; built from the config)")


def read_pb(version, name="fixing-a-bug.md"):
    return tool("Read", {"file_path": str(cache / version / "playbooks" / name)})


def write(projects, sid, records, proj="-some-project"):
    d = work / projects / proj
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{sid}.jsonl").write_text("\n".join(json.dumps(r) for r in records) + "\n")


ENV = {**os.environ, "HOME": str(work / "emptyhome")}


def run(*args, command=None):
    return subprocess.run((command or [sys.executable, "-B", script]) + list(args), capture_output=True, text=True, env=ENV)


A = "projA"
# S1: card 0.35.0, named fixing-a-bug.md and opened it from the cache, changed a file.
write(A, "s1-named-opened", [
    card_hook("0.35.0"), human(f"please fix the bug {PROMPT_SECRET}"),
    say(f"playbook: fixing-a-bug.md - fix it. {ASSISTANT_SECRET}"), read_pb("0.35.0"),
    tool("Edit", {"file_path": f"{PATH_SECRET}/a.py", "old_string": "a", "new_string": "b"}),
    say(f"judge: reviewed, no findings {JUDGE_SECRET}")])
# S2: card 0.35.0, named investigation.md, never opened it, delegated. Bold markup on the line.
write(A, "s2-named-not-opened", [
    card_hook("0.35.0"), human("look into this"), say("**playbook**: investigation.md - dig"),
    tool("Agent", {"subagent_type": "implementer", "prompt": "do"}), say(f"**Judge**: skip: small {JUDGE_SECRET}")])
# S3: card in a system record, skip line, then wrote a file.
write(A, "s3-skip-then-write", [
    card_system("0.35.0"), human("tiny change"), say("playbook: skip: one line"),
    tool("Write", {"file_path": "/x", "content": "y"})])
# S4: card, no playbook line at all, git commit.
write(A, "s4-no-line", [
    card_hook("0.35.0"), human("do a thing"), say("Working on it."),
    tool("Bash", {"command": "git commit -m wip"})])
# S5: other version, skip line, changed nothing.
write(A, "s5-skip-only", [card_hook("0.34.0"), human("what is this"), say("- playbook: skip: a question")])
# S6: no card; version from the cache path it opened (a Bash cat with a ~ free absolute path); named and opened.
write(A, "s6-path-version", [
    human(f"another bug\nplumb session card (plumb 9.9.9-{PROMPT_SECRET}; quoted by a person"), say("playbook: fixing-a-bug.md"),
    tool("Bash", {"command": f"cat {cache / '0.33.0' / 'playbooks' / 'fixing-a-bug.md'}"})])
# (S6's prompt quotes the card: that is a person's text, not the hook's output, so the version stays the path's.)
# S7: an eval run: its first human message is a process-eval prompt.
write(A, "s7-eval", [card_hook("0.35.0"), human(EVAL_PROMPT + " extra"), say("playbook: fixing-a-bug.md"), read_pb("0.35.0")])
# S8: nothing in the main session; a sidechain edits and writes a playbook line. No version anywhere.
write(A, "s8-sidechain-only", [
    human("hello"), say("hi"),
    tool("Edit", {"file_path": "/x"}, side=True), say("playbook: fixing-a-bug.md", side=True),
    human("sidechain prompt", side=True)])
# S9: before the period.
write(A, "s9-old", [card_hook("0.35.0", BEFORE), human("old", ts=BEFORE), say("playbook: fixing-a-bug.md", ts=BEFORE)])
# S10: no human message (only injected context starting with "<" and a tool result).
write(A, "s10-no-human", [
    card_hook("0.35.0"), human("<system-reminder>context</system-reminder>"),
    rec("user", message={"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t", "content": "ok"}]}),
    say("playbook: fixing-a-bug.md")])
# S11: opened from the checkout the command runs from; no card.
write(A, "s11-checkout", [
    human("investigate"), say("playbook: investigation.md"),
    tool("Read", {"file_path": str(root / "playbooks/investigation.md")})])
# S12: a name that is no plumb playbook must not be printed; a card pasted in a tool result is not the card.
write(A, "s12-private-name", [
    human("x"), say(f"playbook: ~/{NAME_SECRET}.md"),
    rec("user", message={"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t",
        "content": "plumb session card (plumb 9.9.9; pasted file"}]})])
# S13: another projects directory, passed with a second --projects-dir; two files named, one opened.
B = "projB"
write(B, "s13-two-named", [
    card_hook("0.35.0"), human("a two step job"),
    say("playbook: fixing-a-bug.md\nlater\nplaybook: writing-tests.md"), read_pb("0.35.0"),
    tool("Edit", {"file_path": "/x"})])
# S14: changed a file, no judge line: a key with no colon, a mid-line mention, a fenced format, a bare
# `judge:` and a `judge: skip:` with no reason are none of them a judge line.
write(B, "s14-changed-no-judge", [human("edit it"), say("judge line missing on purpose\nthe judge: is mid-line\n```\njudge: <model> - <one line>\n```\njudge:\njudge: skip:"), tool("Write", {"file_path": "/x", "content": "y"})])
# S15: changed a file; the judge line is in a sidechain only, so it is not the main session's.
write(B, "s15-judge-sidechain", [human("edit it"), tool("Edit", {"file_path": "/x"}), say(f"judge: {JUDGE_SECRET}", side=True)])
# S16: a judge line but nothing changed or delegated: not in the denominator.
write(B, "s16-judge-no-edit", [human("what is this"), say(f"playbook: skip: a question\njudge: skip: nothing changed {JUDGE_SECRET}")])


LABELS = ("sessions in the period", "with the card", "named a playbook", "named and opened it", "named, not opened",
          "skipped, then changed files or delegated", "skipped", "no line", "changed files or delegated", "  with a judge line",
          "turns that changed files or delegated", "  with a playbook line")


def table(out):
    """The table's rows as {label: [cell per column]}. A label is a row only when two spaces or the end follow it."""
    rows = {}
    for line in out.splitlines():
        for label in LABELS:
            if line.startswith(label) and (line == label or line[len(label):len(label) + 2] == "  "):
                rows[label] = re.split(r"\s{2,}", line[len(label):].strip())
    return rows


base = ["--since", "2026-11-22", "--until", "2026-11-30", "--projects-dir", str(work / A), "--projects-dir", str(work / B)]
r = run(*base)
assert r.returncode == 0, r.stderr
out = r.stdout
rj = run(*base, "--json")
assert rj.returncode == 0, rj.stderr
rep = json.loads(rj.stdout)
cols = rep["columns"]

# Counted: S1 S2 S3 S4 S5 S6 S8 S11 S12 S13 S14 S15 S16. Not counted: S7 (eval prompt), S10 (no human message); S9 is before the period.
assert rep["excluded"] == {"eval": 1, "no human message": 1}, rep["excluded"]
assert (rep["since"], rep["until"]) == ("2026-11-22", "2026-11-30")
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
assert "named, not opened, by file: (not a plumb playbook) 1, investigation.md 1, writing-tests.md 1" in out, out
assert "no line, sessions: s4-no-line" in out and "not counted: eval 1, no human message 1" in out, out

# Nothing a person or the model wrote, and no path outside the plugin, reaches stdout.
for text in (out, rj.stdout):
    for secret in (PROMPT_SECRET, ASSISTANT_SECRET, JUDGE_SECRET, PATH_SECRET, NAME_SECRET, str(work), "pasted file", "9.9.9"):
        assert secret not in text, secret

# --until defaults to today: a session starting now is in the period and one before --since is not.
now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
write("projNow", "now", [card_hook("0.35.0", now), human("now", ts=now), say("playbook: skip: x", ts=now)])
rn = run("--since", "2026-11-22", "--projects-dir", str(work / "projNow"), "--json")
assert rn.returncode == 0 and json.loads(rn.stdout)["columns"]["all"]["skipped"] == 1, rn.stdout + rn.stderr
# A period with nothing in it is a table of zeros, not an error.
r0 = run("--since", "2025-01-01", "--until", "2025-01-02", "--projects-dir", str(work / A))
assert r0.returncode == 0 and "not counted: none" in r0.stdout and table(r0.stdout)["sessions in the period"] == ["0", "0"], r0.stdout

# The wrapper runs the same script.
rw = run(*base, command=[wrapper])
assert rw.returncode == 0 and rw.stdout == out, rw.stderr

# Usage errors exit 2: no --since, a bad date, until before since, no projects directory.
for bad in ([], ["--since", "nope"], ["--since", "2026-11-22", "--until", "2026-11-01", "--projects-dir", str(work / A)],
            ["--since", "2026-11-22", "--projects-dir", str(work / "missing")]):
    assert run(*bad).returncode == 2, bad
assert run("--help").returncode == 0

# --- the review's five defects: each is its own small projects directory ---
def one(name, records, sid="only", extra=()):
    write(name, sid, records)
    for more_sid, more_records, proj in extra:
        write(name, more_sid, more_records, proj)
    r = run("--since", "2026-11-22", "--until", "2026-11-30", "--projects-dir", str(work / name), "--json")
    assert r.returncode == 0, r.stderr
    for secret in (PROMPT_SECRET, ASSISTANT_SECRET, JUDGE_SECRET, "UNIQUE-QUOTED"):
        assert secret not in r.stdout, (name, secret)
    return json.loads(r.stdout)


def hook(text, event="SessionStart", kind="hook_success"):
    return rec("attachment", attachment={"type": kind, "hookEvent": event, "stdout": text})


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

# 2. The named file is the first word after `playbook:`; a later .md is part of the goal.
for line in ("playbook: fixing-a-bug.md - fix it and note it in CHANGELOG.md", "playbook: `fixing-a-bug.md`, then CHANGELOG.md",
             "**playbook:** playbooks/fixing-a-bug.md: also README.md", "playbook: fixing-a-bug.md（原因を直す）",
             "playbook: fixing-a-bug.md。原因を直す"):
    c = one("f2", [human("hi"), say(line), read_pb("0.35.0")])["columns"]["all"]
    assert (c["named"], c["named_opened"], c["named_not_opened"], c["not_opened_files"]) == (1, 1, 0, {}), (line, c)

# 3. `git commit` counts as a command, not as any words of another command or with --dry-run.
git_commits = runpy.run_path(script)["git_commits"]
for yes in ("git commit -m x", "git add . && git commit -m 'a; b'", "cd x; git -C /r commit", "git -c user.name=a commit -m x",
            "FOO=1 git commit -am y", "(git commit)", "git add a | cat\ngit commit", "sudo git commit -m x",
            "env GIT_DIR=x git commit -m x", "git commit -n -m x"):
    assert git_commits(yes), yes
for no in ("git log --grep commit", "git config commit.template", "git commit --dry-run", "echo 'git commit'", 'echo "git commit"',
           "git status && git diff commit", "grep -rn commit .", "git commit-tree abc", ""):
    assert not git_commits(no), no
c = one("f3", [human("hi"), tool("Bash", {"command": "git log --grep commit && git commit --dry-run"})])["columns"]["all"]
assert c["no_line"] == 0, c

# 4. A skill named on the line is not a playbook: not named, not a skip, not a missing line. JSON counts it.
c = one("f4", [human("hi"), say("playbook: plumb:verify"), tool("Skill", {"skill": "plumb:verify"}),
               tool("Edit", {"file_path": "/x"})])["columns"]["all"]
assert (c["named"], c["named_opened"], c["named_not_opened"], c["skipped"], c["no_line"], c["named_skill"]) == (0, 0, 0, 0, 0, 1), c

# 5. One session id under two project directories counts once, from the copy with the most records.
short = [card_hook("0.35.0"), human("two homes"), say("playbook: skip: x")]
long = short + [tool("Edit", {"file_path": "/x"})]
for first, second in (("-dir-a", "-dir-b"), ("-dir-b", "-dir-a")):
    c = one("f5" + first, short, sid="same-session", extra=[("same-session", long, second)])["columns"]["all"]
    assert (c["sessions"], c["skipped"], c["skipped_changed"]) == (1, 1, 1), (first, c)
write("f5-eval", "dup-eval", [human(EVAL_PROMPT)], proj="-dir-a")
write("f5-eval", "dup-eval", [human(EVAL_PROMPT)], proj="-dir-b")
r5 = run("--since", "2026-11-22", "--until", "2026-11-30", "--projects-dir", str(work / "f5-eval"), "--json")
assert json.loads(r5.stdout)["excluded"] == {"eval": 1}, r5.stdout

# 6. Lanes are counted apart from owner sessions; per-turn work counts edits and delegations per human turn;
#    only bundled plumb skill names appear in skills_opened.
is_lane = runpy.run_path(script)["is_lane"]
assert is_lane("Read /repo/.plumb/run/native/release.md and follow it precisely.")
assert not is_lane("Read /repo/.plumb/run/native/release.md and summarize it.")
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
