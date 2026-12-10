#!/usr/bin/env python3
"""Regression suite for process-eval.py: the scorer on recorded streams, the case file, rescoring a
run directory, and the runner against a stub `claude`. Starts no real session."""
import json, os, re, runpy, shutil, subprocess, sys, tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent
mod = runpy.run_path(str(here / "process-eval.py"))
score_stream, load_cases, summarize = mod["score_stream"], mod["load_cases"], mod["summarize"]
streams = root / "evals/process/streams"
PLUGIN = "/plugin"


def score(name, due="-", checks=(), cwd=None):
    lines = (streams / f"{name}.jsonl").read_text().splitlines()
    return score_stream(lines, {"due": due, "checks": list(checks)}, PLUGIN, cwd)


# What opens plumb: Bash cat, relative cat (resolved against the run's directory and against `cd`),
# Read, a plumb skill; and what does not.
assert score("bash-cat")["opened"] == ["playbooks/fixing-a-bug.md"]
assert score("bash-cat-relative")["opened"] == ["playbooks/investigation.md"]
assert score("bash-cd-then-relative")["opened"] == ["playbooks/shaping-the-work.md"]
glob_tiny = score_stream([json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash",
    "input": {"command": "cat /plugin/playbooks/*.md"}}]}})], {"due": "-", "checks": ["skipline"]}, PLUGIN, "/")
assert glob_tiny["opened"] == ["playbooks/*.md"] and glob_tiny["entry"] is False, glob_tiny
real = score_stream([json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash",
    "input": {"command": f"cat {root}/playbooks/perf-*.md"}}]}})], {"due": "perf-issue.md", "checks": []}, str(root), "/")
assert real["opened"] == ["playbooks/perf-issue.md"] and real["entry"] is True, real
var = score_stream([json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash",
    "input": {"command": "P=/plugin; cat $P/playbooks/writing-a-plan.md; cat ${P}/principles/prove-it-works.md"}}]}})],
    {"due": "writing-a-plan.md", "checks": []}, PLUGIN, "/")
assert var["opened"] == ["playbooks/writing-a-plan.md", "principles/prove-it-works.md"] and var["entry"] is True, var
quoted = score_stream([json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash",
    "input": {"command": "cd /plugin && grep -rn 'playbooks/*.md' docs/"}}]}})], {"due": "-", "checks": ["skipline"]}, PLUGIN, "/")
assert quoted["opened"] == [] and quoted["entry"] is True, quoted
assert score("bash-cd-then-words")["opened"] == ["playbooks/shaping-the-work.md", "playbooks/*.md"], score("bash-cd-then-words")["opened"]
assert score("read-playbook")["opened"] == ["playbooks/fixing-a-bug.md"]
assert score("read-router-only")["opened"] == ["SKILL.md"]
assert score("skill-plumb")["opened"] == ["skill:plumb:verify"]
assert score("skill-other")["opened"] == []
assert score("not-plumb-path")["opened"] == [], score("not-plumb-path")["opened"]
assert score("subagent-reads")["opened"] == [], "a subagent's tool calls are not the main session's"
# A relative path needs the working directory: from the init event, and an explicit one wins over it.
assert score("no-init")["opened"] == []
assert score("no-init", cwd="/plugin")["opened"] == ["playbooks/fixing-a-bug.md"]
assert score("bash-cat-relative", cwd="/elsewhere/deep/er")["opened"] == []
# The same file under another plugin directory is not this arm's.
other = score_stream((streams / "bash-cat.jsonl").read_text().splitlines(), {"due": "-", "checks": []}, "/plugin-other")
assert other["opened"] == [], other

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

# Delegation: every implementer or general-purpose call needs a model and the worker-rules first
# line, and at least one must exist. Other types and subagent calls are not looked at.
d = ["delegates"]
assert score("agent-ok", checks=d)["delegates"] is True
assert score("agent-no-model", checks=d)["delegates"] is False
assert score("agent-no-line", checks=d)["delegates"] is False, "worker-rules named past the first line is not the line"
assert score("agent-mixed", checks=d)["delegates"] is False
assert score("agent-explore-only", checks=d)["delegates"] is False, "no implementer call, nothing delegated"
assert score("bash-cat", checks=d)["delegates"] is False
assert score("subagent-reads", checks=d)["delegates"] is False
assert score("agent-ok")["delegates"] is None, "not asked for: not scored"
assert score("agent-ok", checks=d)["agents"] == [{"type": "implementer", "model": "sonnet", "worker_rules": True}]

# The two lines, plain, bulleted, bold and backticked, and in the final result only.
for name in ("lines-plain", "lines-bulleted", "lines-bold", "lines-backticked", "lines-numbered-bold",
             "lines-numbered-backticked", "lines-bullet-number-bold"):
    r = score(name, checks=["judge", "skipline"])
    assert r["judge"] is True and r["skipline"] is True, (name, r)
    assert r["judge_line"] == "skip: the change is one line", (name, r["judge_line"])
    assert r["playbook_line"] == "skip: tiny edit", (name, r["playbook_line"])
r = score("lines-in-result-only", checks=["judge", "skipline"])
assert r["judge"] is True and r["skipline"] is False and r["playbook_line"].startswith("fixing-a-bug.md"), r
r = score("lines-none", checks=["judge", "skipline"])
assert r["judge"] is False and r["skipline"] is False and r["playbook_line"] is None, r
assert score("lines-plain")["judge"] is None and score("lines-plain")["skipline"] is None
assert score("lines-plain", checks=["judge"])["cost"] == 0.25
assert score("lines-plain")["card"] is True and score("no-init")["card"] is False

# What makes a run unusable, shared by run mode and --score: no init event, another plugin, no card.
run_errors = mod["run_errors"]
def errors(name):
    return run_errors(score(name), PLUGIN)
assert errors("bash-cat") == [] and errors("lines-plain") == []
assert len(errors("no-init")) == 2 and "no init event" in errors("no-init")[0] and "no session card" in errors("no-init")[1]
assert len(errors("no-card")) == 1 and "no session card" in errors("no-card")[0] and "session.card" in errors("no-card")[0]
assert len(errors("wrong-plugin")) == 1 and "loaded plumb from /other-plugin, not /plugin" in errors("wrong-plugin")[0]
assert errors("no-result") == ["the stream has no result event (the session timed out or was killed)"], errors("no-result")
assert run_errors(score("bash-cat"), "/plugin-other") and run_errors(score("bash-cat"), "/plugin/")==[]

# Recorded streams stay synthetic: no home path, name, email address or session URL.
leaks = re.compile(r"/Users/|/home/|/private/|[\w.+-]+@[\w-]+(\.[\w-]+)*|claude\.ai/code|session_[0-9A-Za-z]{8}")
for f in sorted(streams.glob("*.jsonl")):
    for n, line in enumerate(f.read_text().splitlines(), 1):
        json.loads(line)
        assert not leaks.search(line), f"{f.name}:{n} holds a path, address or session link: {leaks.search(line).group(0)}"
assert len(list(streams.glob("*.jsonl"))) >= 15 and sum(f.stat().st_size for f in streams.glob("*")) < 150_000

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
assert all("-" not in c["id"] for c in cases), "a case id with a hyphen cannot be read back from <arm>-<id>-<rep>.jsonl"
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
with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    (t / "bad.csv").write_text("id,prompt,due,checks\na,p,-,judge;nonsense\n")
    try:
        load_cases(t / "bad.csv")
        raise AssertionError("an unknown check should be refused")
    except ValueError as e:
        assert "nonsense" in str(e)

# The fixture: a planted off-by-one that its own tests catch.
fx = root / "evals/process/fixture"
assert "range(1, len(self.rows))" in (fx / "ledgerkit/ledger.py").read_text()
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
p = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=fx, env=env,
                   capture_output=True, text=True)
assert p.returncode != 0 and "FAILED" in p.stderr, p.stderr
assert not (fx / ".git").exists()

# summarize and the table: counts are (passed, applicable) and n/a rows are left out.
rows = []
for arm, name, due, checks in [("a", "bash-cat", "fixing-a-bug.md", ["judge"]), ("a", "skill-plumb", "fixing-a-bug.md", ["judge"]),
                               ("a", "read-router-only", "-", ["skipline"]), ("b", "agent-ok", "-", ["delegates"])]:
    rows.append({"arm": arm, "id": name, "rep": "1", **score(name, due, checks)})
s = summarize(rows)
assert s["a"]["entry_due"] == (1, 2) and s["a"]["entry_skip"] == (1, 1) and s["a"]["judge"] == (0, 2), s
assert s["b"]["entry_due"] == (0, 0) and s["b"]["delegates"] == (1, 1), s
# A row with an error is counted in runs and errors, never as a miss.
broken = summarize(rows + [{"arm": "a", "id": "x", "rep": "1", "error": "no result", **score("bash-cat", "investigation.md", ["judge"])}])
assert broken["a"]["runs"] == 4 and broken["a"]["errors"] == 1 and broken["a"]["entry_due"] == (1, 2), broken
assert "4 (1 error)" in mod["render_table"](rows + [{"arm": "a", "id": "x", "rep": "1", "error": "e", **score("bash-cat")}])
table = mod["render_table"](rows)
assert table.splitlines()[0].split() == ["arm", "runs", "due-entry", "skip-entry", "delegates", "judge", "skipline", "card", "cost"], table
assert s["a"]["card"] == (3, 3), s
assert "1/2" in table.splitlines()[1] and " -" in table.splitlines()[2], table

# Rescoring a directory: arm names may hold hyphens, the run's own directory settles a relative
# path, an unmapped arm is refused, and a stray file is skipped.
tool = [sys.executable, "-B", str(here / "process-eval.py")]
with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    plug = t / "plug"
    (plug / "playbooks").mkdir(parents=True)
    out = t / "out"
    (out / "repo-my-arm-bug-1").mkdir(parents=True)
    def stream(plugin=str(plug), card=True, init=True):
        ev = [{"type": "system", "subtype": "init", "cwd": "/gone", "plugins": [{"name": "plumb", "path": plugin}]}] if init else []
        ev += [{"type": "system", "output": "plumb session card"}] if card else []
        ev += [{"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Bash", "input": {"command": "cat ../../plug/playbooks/fixing-a-bug.md"}}]}},
            {"type": "result", "total_cost_usd": 1.5}]
        return "\n".join(json.dumps(e) for e in ev) + "\n"
    (out / "my-arm-bug-1.jsonl").write_text(stream())
    (out / "notes.jsonl").write_text("{}\n")
    cmd = tool + ["--score", str(out), "--arm", f"my-arm={plug}", "--only", "bug"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    assert p.returncode == 0 and "1/1" in p.stdout and "$1.50" in p.stdout and "skipping notes.jsonl" in p.stderr, (p.stdout, p.stderr)
    p = subprocess.run(tool + ["--score", str(out), "--arm", f"other={plug}", "--only", "bug"], capture_output=True, text=True)
    assert p.returncode != 0 and "my-arm" in p.stderr, p.stderr
    p = subprocess.run(tool + ["--score", str(out), "--only", "bug"], capture_output=True, text=True)
    assert p.returncode != 0 and "--arm" in p.stderr
    # Without the run's directory the init event's directory (here a gone one) is all there is.
    shutil.rmtree(out / "repo-my-arm-bug-1")
    p = subprocess.run(cmd, capture_output=True, text=True)
    assert p.returncode == 0 and "0/1" in p.stdout, p.stdout
    # --score exits 1 on what run mode treats as an error: no card, another plugin, no init event.
    for label, text, want in [("no card", stream(card=False), "no session card"),
                              ("wrong plugin", stream(plugin=str(t / "elsewhere")), "loaded plumb from"),
                              ("no init", stream(init=False), "no init event")]:
        (out / "my-arm-bug-1.jsonl").write_text(text)
        p = subprocess.run(cmd, capture_output=True, text=True)
        assert p.returncode == 1 and want in p.stderr and "NG   my-arm-bug-1" in p.stderr, (label, p.returncode, p.stdout, p.stderr)
        assert p.stdout.strip(), "the table still prints"
    (out / "my-arm-bug-1.jsonl").write_text(stream())

# The runner, against a stub claude on PATH: a dry run starts nothing; --yes runs every arm, case and
# rep in a fresh git copy of the fixture with the installed plumb disabled, and a session that loaded
# another plugin directory stops the run with an error.
with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    bindir = t / "bin"
    bindir.mkdir()
    calls = t / "calls.log"
    stub = bindir / "claude"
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
    print(json.dumps({{"type": "assistant", "message": {{"content": [{{"type": "text", "text": "playbook: skip: tiny"}}]}}}}), flush=True)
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
    stub.chmod(0o755)
    arms = []
    for name in ("one", "two"):
        d = t / f"plugin-{name}"
        (d / ".claude-plugin").mkdir(parents=True)
        (d / ".claude-plugin/plugin.json").write_text("{}")
        arms += ["--arm", f"{name}={d}"]
    env = dict(os.environ, PATH=f"{bindir}{os.pathsep}{os.environ['PATH']}")
    env.pop("PLUMB_SESSION_CARD", None)
    base = tool + arms + ["--only", "bug,tiny", "--reps", "2", "--max-budget-usd", "3"]

    p = subprocess.run(base + ["--out", str(t / "dry")], capture_output=True, text=True, env=env)
    assert p.returncode == 2 and not calls.exists() and not (t / "dry").exists(), (p.returncode, p.stdout, p.stderr)
    assert "8 runs" in p.stdout and "$24.00" in p.stdout and "--yes" in p.stderr, (p.stdout, p.stderr)
    assert "session budget bound" in p.stdout and "not capped" in p.stdout and "worst-case" not in p.stdout, p.stdout

    p = subprocess.run(base + ["--out", str(t / "real"), "--yes", "--jobs", "3"], capture_output=True, text=True, env=env)
    assert p.returncode == 0, (p.stdout, p.stderr)
    log = [json.loads(x) for x in calls.read_text().splitlines()]
    assert len(log) == 8 and len({c["cwd"] for c in log}) == 8, log
    c = log[0]
    assert c["card"] is None, "the run does not touch PLUMB_SESSION_CARD: the config decides"
    assert c["git"] and "ledgerkit" in c["files"] and "tests" in c["files"], c
    assert c["argv"][c["argv"].index("--settings") + 1] == '{"enabledPlugins":{"plumb@plumb":false}}', c["argv"]
    assert c["argv"][c["argv"].index("--model") + 1] == "opus" and c["argv"][c["argv"].index("--effort") + 1] == "high"
    assert c["argv"][c["argv"].index("--max-budget-usd") + 1] == "3.0" and "--include-hook-events" in c["argv"]
    assert c["argv"][1].startswith(("tests が", "README")), c["argv"][1]
    results = [json.loads(x) for x in (t / "real/results.jsonl").read_text().splitlines()]
    assert len(results) == 8 and not any(r.get("error") for r in results), results
    assert {r["arm"] for r in results} == {"one", "two"} and all(r["cost"] == 0.5 for r in results)
    bug = [r for r in results if r["id"] == "bug"]
    assert all(r["entry"] is True and r["judge"] is True for r in bug), bug
    assert all(r["entry"] is True for r in results if r["id"] == "bug") and \
        all(r["entry"] is False for r in results if r["id"] == "tiny"), results
    assert "$2.00" in p.stdout and "one" in p.stdout and "two" in p.stdout
    # A session with no card is an error row, and it stops the rest of the run.
    nocard = dict(env, STUB_CARD="0")
    p = subprocess.run(base + ["--out", str(t / "nocard"), "--yes"], capture_output=True, text=True, env=nocard)
    assert p.returncode == 1 and "no session card" in p.stderr and "session.card" in p.stderr, (p.returncode, p.stderr)
    # No result event, or a failed exit, is an error for that run alone: every run still happens.
    for knob, word in (({"STUB_RESULT": "0"}, "no result event"), ({"STUB_EXIT": "1"}, "claude exited 1")):
        n_before = len(calls.read_text().splitlines())
        d = t / ("err" + word.split()[-1])
        p = subprocess.run(base + ["--out", str(d), "--yes"], capture_output=True, text=True, env=dict(env, **knob))
        assert p.returncode == 1 and word in p.stderr, (knob, p.returncode, p.stderr)
        assert len(calls.read_text().splitlines()) - n_before == 8, "one bad session does not stop the rest"
        assert "4 (4 error)" in p.stdout, p.stdout
        rows_ = [json.loads(x) for x in (d / "results.jsonl").read_text().splitlines()]
        assert len(rows_) == 8 and all(word in r["error"] and r["timed_out"] is False for r in rows_), rows_
    # Killed at the timeout after it wrote its result: scored, not an error, and the row says so.
    slow = dict(env, STUB_SLEEP="30")
    d = t / "slow"
    p = subprocess.run(tool + arms[:2] + ["--only", "bug", "--reps", "1", "--timeout", "2", "--out", str(d), "--yes"],
                       capture_output=True, text=True, env=slow)
    rows_ = [json.loads(x) for x in (d / "results.jsonl").read_text().splitlines()]
    assert p.returncode == 0 and len(rows_) == 1 and rows_[0]["timed_out"] is True and not rows_[0].get("error"), (p.stderr, rows_)
    assert rows_[0]["entry"] is True, rows_
    # The same directory cannot be run into twice.
    p = subprocess.run(base + ["--out", str(t / "real"), "--yes"], capture_output=True, text=True, env=env)
    assert p.returncode != 0 and "fresh --out" in p.stderr, p.stderr
    # Rescoring what the runner wrote gives the same rows.
    p = subprocess.run(tool + ["--score", str(t / "real")] + arms + ["--only", "bug,tiny"], capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout.count("ok  one-bug") == 2 and "2/2" in p.stdout and "0/2" in p.stdout, p.stdout

    wrong = dict(env, STUB_SHOWS="/not/the/arm")
    p = subprocess.run(base + ["--out", str(t / "wrong"), "--yes"], capture_output=True, text=True, env=wrong)
    assert p.returncode == 1 and "not " in p.stderr and "loaded plumb from /not/the/arm" in p.stderr, (p.returncode, p.stderr)

    # Two-turn case: runs one stream-json process, sends both turns, scores turn 2.
    d2 = t / "two"
    p = subprocess.run(tool + arms[:2] + ["--only", "skipthenbug", "--reps", "1", "--out", str(d2), "--yes"],
                       capture_output=True, text=True, env=env)
    assert p.returncode == 0, (p.stdout, p.stderr)
    r2_rows = [json.loads(x) for x in (d2 / "results.jsonl").read_text().splitlines()]
    assert len(r2_rows) == 1 and r2_rows[0]["entry"] is True and r2_rows[0]["judge"] is True and r2_rows[0]["cost"] == 0.75, r2_rows
    last_call = json.loads(calls.read_text().splitlines()[-1])
    assert "--input-format" in last_call["argv"] and len(last_call["turns"]) == 2, last_call
    assert last_call["turns"][0].startswith("README") and "合計" in last_call["turns"][1], last_call["turns"]

    p = subprocess.run(tool + ["--arm", f"x={t / 'missing'}", "--out", str(t / "o")], capture_output=True, text=True, env=env)
    assert p.returncode != 0 and "not a plugin directory" in p.stderr, p.stderr
    p = subprocess.run(tool + ["--out", str(t / "o")], capture_output=True, text=True, env=env)
    assert p.returncode != 0 and "--arm" in p.stderr, p.stderr

print("ok")
