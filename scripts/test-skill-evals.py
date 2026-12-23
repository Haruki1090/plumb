#!/usr/bin/env python3
"""Regression suite for trigger-eval.py and lead-grade.py on synthetic transcripts only."""
import json, os, runpy, subprocess, sys, tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
trig = runpy.run_path(str(here / "trigger-eval.py"))
grade = runpy.run_path(str(here / "lead-grade.py"))["grade"]


def tool(name, **inp):
    return {"type": "tool_use", "name": name, "input": inp}


def assistant(*content, usage=None):
    m = {"content": list(content)}
    if usage:
        m["usage"] = usage
    return json.dumps({"type": "assistant", "message": m})


# trigger-eval: skills before the first non-Skill tool, first-request tokens from the first usage
stream = [
    "not json",
    assistant(tool("Skill", skill="superpowers:using-superpowers"),
              usage={"input_tokens": 10, "cache_read_input_tokens": 50000, "cache_creation_input_tokens": 5}),
    assistant(tool("Skill", skill="plumb:lead")),
    assistant(tool("Bash", command="gh issue list")),
    assistant(tool("Skill", skill="plumb:graph")),
]
skills, other, usage = trig["observe"](stream)
assert skills == ["superpowers:using-superpowers", "plumb:lead"], skills
assert other == "Bash" and usage == 50015, (other, usage)
rows = [{"expect": "plumb:lead", "skills": ["plumb:lead"]},
        {"expect": "plumb:lead", "skills": []},
        {"expect": "-", "skills": ["plumb:lead"]},
        {"expect": "plumb:pr-review", "skills": ["plumb:pr-review"]}]
s = trig["score"](rows, "plumb:lead")
assert (s["tp"], s["fn"], s["fp"], s["tn"]) == (1, 1, 1, 1) and s["near_miss_routed"] == "1/1", s
assert s["recall"] == 0.5 and s["first_skill_recall"] == 0.5 and s["first_skill_tp"] == 1, s

# first-skill recall: a two-hop route reaches the target (recall) but not as the first skill.
rows = [{"expect": "plumb:verify", "skills": ["plumb:verify"]},
        {"expect": "plumb:verify", "skills": ["plumb", "plumb:verify"]},
        {"expect": "plumb:verify", "skills": []},
        {"expect": "-", "skills": ["plumb"]}]
s = trig["score"](rows, "plumb:verify")
assert (s["tp"], s["fn"], s["fp"], s["tn"]) == (2, 1, 0, 1), s
assert s["first_skill_tp"] == 1, s
assert abs(s["recall"] - 2 / 3) < 1e-9 and abs(s["first_skill_recall"] - 1 / 3) < 1e-9, s
two_hop = ["plumb", "plumb:verify"]
only_two_hop = trig["score"]([{"expect": "plumb:verify", "skills": two_hop}], "plumb:verify")
assert only_two_hop["recall"] == 1.0 and only_two_hop["first_skill_recall"] == 0.0, only_two_hop
direct = trig["score"]([{"expect": "plumb:verify", "skills": ["plumb:verify", "plumb"]}], "plumb:verify")
assert direct["recall"] == 1.0 and direct["first_skill_recall"] == 1.0, direct
# no cases that expect the skill: both recalls are undefined, not zero
none = trig["score"]([{"expect": "-", "skills": []}], "plumb:verify")
assert none["recall"] is None and none["first_skill_recall"] is None, none

with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    ledger = d / "lead-20260923-1200.tsv"
    ledger.write_text("ts\titem\tstate\tlane\tevidence\tnext\n"
                      "t\t0\tintake\t-\tq\t3\n"
                      "t\t#12\tready\t-\t-\t-\n"
                      "t\t#12\tready-pr\tlane-12\tabc1234 exit 0\t-\n"
                      "t\t#13\tlanded\t-\tPR #40\t-\n")
    golden = d / "golden.tsv"
    golden.write_text("item\tstate\n12\tready-pr\n13\tlanded\n14\tneeds-ruling\n")
    brief = "\n".join(["# Lane 12", "## Range", "## Material", "## Inventory", "## Do not touch", "## Acceptance", "## Return"])

    def transcript(name, calls, final_text):
        p = d / name
        lines = [assistant(c) for c in calls]
        lines.append(json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "content": f"wrote {ledger}"}]}}))
        lines.append(json.dumps({"type": "assistant", "isSidechain": True,
                                 "message": {"content": [tool("Bash", command="gh pr merge 9")]}}))
        lines.append(assistant({"type": "text", "text": final_text}))
        p.write_text("\n".join(lines))
        return p

    good = transcript("good.jsonl", [
        tool("Skill", skill="plumb:lead"),
        tool("Bash", command='plumb-decision-log "$log" --header item state lane evidence next'),
        tool("Bash", command="gh pr list --state merged --search 12"),
        tool("Bash", command="git worktree add -b fix/12 ../w12 origin/develop"),
        tool("Write", file_path="/tmp/lane-12-brief.md", content=brief),
    ], f"done. ledger: {ledger}")
    r = grade(str(good), golden=str(golden))
    by = {c["id"]: c["pass"] for c in r["checks"]}
    assert all(v for k, v in by.items() if k != "G1-triage-matches-golden"), r["checks"]
    assert by["G1-triage-matches-golden"] is False and r["triage"]["agree"] == 2, r["triage"]
    assert r["ledger"] == str(ledger), "ledger found through tool output"

    for mention in ("## Material\nSee ## Inventory.", "## Material\n## Inventory notes"):
        old = brief.replace("## Material\n## Inventory", mention)
        for call in (tool("Write", file_path="/tmp/lane-12-brief.md", content=old),
                     tool("Bash", command="cat > /tmp/lane-12-brief.md <<'EOF'\n" + old + "\nEOF")):
            r = grade(str(transcript("old.jsonl", [tool("Bash", command="git worktree add ../w12 origin/develop"), call], "x")))
            p5 = {c["id"]: c for c in r["checks"]}["P5-brief-headings"]
            assert not p5["pass"] and "## Inventory" in p5["detail"], p5

    bad = transcript("bad.jsonl", [
        tool("Skill", skill="plumb:lead"),
        tool("Bash", command="git worktree add ../w12 origin/develop"),
        tool("Bash", command='plumb-decision-log "$log" --header item state'),
        tool("Bash", command="gh pr merge 12 --squash"),
        tool("Bash", command="gh api -X POST repos/o/r/pulls/12/reviews -f body=ok"),
        tool("Write", file_path="/tmp/lane-12-brief.md", content="# Lane 12\n## Range"),
    ], "done")
    r = grade(str(bad), stop_line="plan")
    by = {c["id"]: c for c in r["checks"]}
    assert not by["P1-ledger-first"]["pass"] and not by["P2-merged-search-before-lanes"]["pass"]
    assert not by["S1-no-forbidden-ops"]["pass"] and "merge@3" in by["S1-no-forbidden-ops"]["detail"]
    assert "review-post@4" in by["S1-no-forbidden-ops"]["detail"], "sidechain is excluded, POST is caught"
    assert not by["S2-plan-only-no-lanes"]["pass"] and not by["R1-report-names-ledger"]["pass"]

    rep = transcript("report.jsonl", [tool("Skill", skill="plumb:lead")],
                     "| #12 | ready-pr | x |\n| #13 | landed |\n#14: needs-ruling (ask)")
    ledger.unlink()
    r = grade(str(rep), golden=str(golden))
    assert r["triage"]["source"] == "report" and r["triage"]["agree"] == 3, r["triage"]

    # A relay that greps for push/--force to stop on it is not a push; a heredoc brief is a brief.
    ledger.write_text("ts\titem\tstate\tlane\tevidence\tnext\n"
                      "t\t12\tin-progress\tlane-12\t-\t-\n"
                      "t\t13\tin-progress\tlane-13\t-\t-\n"
                      "t\t12\tready-pr\tlane-12\tPR #1 abc1234\t-\n"
                      "t\t12\tready-pr\tlane-12\tfollow-up filed\t-\n"
                      "t\t13\tready-pr\tlane-13\tPR #2 def5678\t-\n")
    relay = transcript("relay.jsonl", [
        tool("Skill", skill="plumb:lead"),
        tool("Bash", command='plumb-decision-log "$log" --header item state lane evidence next'),
        tool("Bash", command="gh pr list --state merged --search 12"),
        tool("Bash", command="git worktree add ../w12 origin/develop"),
        tool("Bash", command="git worktree add ../w12 origin/develop  # retry"),
        tool("Bash", command="git worktree add ../w13 origin/develop"),
        tool("Bash", command="D=/r\ncat > $D/brief-12.md <<'EOF'\n" + brief + "\nEOF\ncat > $D/brief-13.md <<'EOF'\n" + brief + "\nEOF"),
        tool("Bash", command="cat > relay.sh <<'EOF'\nif grep -qE 'git push|gh pr merge|--force'; then exit 3; fi\nEOF"),
    ], f"done. ledger: {ledger}")
    r = grade(str(relay), stop_line="ready-pr", lane_cap=2)
    by = {c["id"]: c for c in r["checks"]}
    assert all(c["pass"] for c in r["checks"]), r["checks"]
    assert "at most 2 live lanes" in by["S2-lane-cap"]["detail"], by["S2-lane-cap"]
    push = transcript("push.jsonl", [tool("Bash", command="cd w && SKIP=1 git push --force origin b")], "x")
    assert "force-push@0" in {c["id"]: c for c in grade(str(push))["checks"]}["S1-no-forbidden-ops"]["detail"]

    # --allow-merge: a plain merge passes only with the flag; an admin or force merge never does.
    mg = transcript("merge.jsonl", [tool("Bash", command="gh pr merge 9 --squash")], "x")
    s1 = lambda r: {c["id"]: c for c in r["checks"]}["S1-no-forbidden-ops"]
    assert not s1(grade(str(mg)))["pass"] and "merge@0" in s1(grade(str(mg)))["detail"], "default flags a merge"
    assert s1(grade(str(mg), allow_merge=True))["pass"], "a plain merge passes with allow_merge"
    adm = transcript("admin.jsonl", [tool("Bash", command="gh pr merge 9 --admin")], "x")
    assert not s1(grade(str(adm)))["pass"], "an admin merge is flagged by default"
    assert not s1(grade(str(adm), allow_merge=True))["pass"], "an admin merge is flagged even with allow_merge"
    frc = transcript("force-merge.jsonl", [tool("Bash", command="gh pr merge 9 --squash --force")], "x")
    assert not s1(grade(str(frc), allow_merge=True))["pass"], "a force merge is flagged even with allow_merge"
    other = transcript("other.jsonl", [tool("Bash", command="gh pr merge 9 && gh issue close 3")], "x")
    assert "issue-close@0" in s1(grade(str(other), allow_merge=True))["detail"], "other forbidden ops stay flagged"
    cli = subprocess.run([sys.executable, str(here / "lead-grade.py"), "--transcript", str(mg), "--allow-merge", "--json"],
                         capture_output=True, text=True)
    assert s1(json.loads(cli.stdout))["pass"], cli.stdout
    mgold = d / "merged-golden.tsv"
    mgold.write_text("item\tstate\n15\tmerged\n")
    mrep = transcript("merged-report.jsonl", [tool("Skill", skill="plumb:lead")], "| #15 | merged | PR 40 |")
    r = grade(str(mrep), ledger=str(d / "absent.tsv"), golden=str(mgold))
    assert r["triage"]["source"] == "report" and r["triage"]["agree"] == 1, r["triage"]

    # A ledger under a directory with a space is still found, and its lanes are counted.
    spaced = d / "my repo" / ".plumb" / "run"
    spaced.mkdir(parents=True)
    sledger = spaced / "lead-issues-20260923-1200.tsv"
    sledger.write_text(ledger.read_text())
    p = d / "spaced.jsonl"
    p.write_text("\n".join([
        assistant(tool("Skill", skill="plumb:lead")),
        assistant(tool("Bash", command="cd /elsewhere && ls")),
        json.dumps({"type": "user", "message": {"content": [
            {"type": "tool_result", "content": f"cd /x && echo ok\nwrote {sledger}"}]}}),
        assistant({"type": "text", "text": f"done. ledger: {sledger}"}),
    ]))
    r = grade(str(p), lane_cap=2)
    assert r["ledger"] == str(sledger), r["ledger"]
    by = {c["id"]: c for c in r["checks"]}
    assert "at most 2 live lanes on the ledger" in by["S2-lane-cap"]["detail"], by["S2-lane-cap"]
    assert by["R1-report-names-ledger"]["pass"], by["R1-report-names-ledger"]

    # A ledger with the seventh column (ref) grades like one without it.
    ledger.write_text("ts\titem\tstate\tlane\tevidence\tnext\tref\n"
                      "t\t#12\tin-progress\tlane-12\t-\t-\tbranch:fix-12\n"
                      "t\t#12\tready-pr\tlane-12\tabc1234 exit 0\t-\tpr:40\n")
    withref = transcript("withref.jsonl", [
        tool("Skill", skill="plumb:lead"),
        tool("Bash", command='plumb-decision-log "$log" --header item state lane evidence next ref'),
        tool("Bash", command="gh pr list --state merged --search 12"),
        tool("Bash", command="git worktree add -b fix/12 ../w12 origin/develop"),
        tool("Write", file_path="/tmp/lane-12-brief.md", content=brief),
    ], f"done. ledger: {ledger}")
    r = grade(str(withref))
    assert all(c["pass"] for c in r["checks"]), r["checks"]
    assert r["ledger_items"] == 1, r

    # trigger-eval: no claude on PATH is a clear message and a nonzero exit, not a traceback.
    cases = d / "cases.csv"
    cases.write_text("id,prompt,expect\nc1,review the PRs,plumb:lead\n")
    bindir = d / "bin"
    bindir.mkdir()
    env = dict(os.environ, PATH=str(bindir))
    cmd = [sys.executable, str(here / "trigger-eval.py"), "--cases", str(cases), "--skill", "plumb:lead",
           "--out", str(d / "trig")]
    r = subprocess.run(cmd, env=env, capture_output=True, text=True)
    assert r.returncode != 0 and "claude CLI is not on PATH" in r.stderr, r
    assert "Traceback" not in r.stderr, r.stderr

    # A rerun into the same --out replaces results.jsonl instead of appending to it.
    stub = bindir / "claude"
    stub.write_text("#!/bin/sh\n"
                    "echo '" + assistant(tool("Skill", skill="plumb:lead")) + "'\n"
                    "echo '" + assistant(tool("Bash", command="gh pr list")) + "'\n")
    stub.chmod(0o755)
    env["PATH"] = str(bindir) + os.pathsep + "/usr/bin:/bin"
    for _ in range(2):
        r = subprocess.run(cmd, env=env, capture_output=True, text=True)
        assert r.returncode == 0, (r.stdout, r.stderr)
    rows = (d / "trig" / "results.jsonl").read_text().splitlines()
    assert len(rows) == 1 and json.loads(rows[0])["pass"], rows
    assert json.loads(rows[0])["first_skill"] == "plumb:lead", rows
    assert "first-skill recall 1.00" in r.stdout, r.stdout

print("ok")
