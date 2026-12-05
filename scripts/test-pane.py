#!/usr/bin/env python3
"""Regression suite for `plumb-pane`, against a fake `rex` only.

    python3 -B scripts/test-pane.py

One `ok` / `NG` line per case; exit 1 when any case is NG. Everything runs offline under tempfile.mkdtemp():
the fake `rex` is a small script passed through PLUMB_REX that answers each block from a scripted list in a
JSON file, one entry per call (the last entry repeats), and counts the calls. A real rex is never run.
Polls use the shortest interval the command allows (`--interval 0.2`); no test-only override exists.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parent
SCRIPT = HERE / "pane.py"
BIN = PLUGIN / "bin" / "plumb-pane"
ROOT = Path(tempfile.mkdtemp(prefix="plumb-pane-test-"))
FAILED: list[str] = []
_counter = [0]

FAKE_REX = """#!%s
import json, os, sys, time
args = sys.argv[1:]
if len(args) != 4 or args[:2] != ["do", "-b"] or args[3] != "com.superlogical.terminal.program_status":
    sys.exit("unexpected arguments: %%r" %% args)
block = args[2]
with open(os.environ["FAKE_REX_SCRIPT"]) as handle:
    steps = json.load(handle)[block]
counter = os.environ["FAKE_REX_SCRIPT"] + "." + block + ".calls"
try:
    with open(counter) as handle:
        calls = int(handle.read())
except FileNotFoundError:
    calls = 0
with open(counter, "w") as handle:
    handle.write(str(calls + 1))
step = steps[min(calls, len(steps) - 1)]
if step == "hang":
    time.sleep(60)
    sys.exit(1)
if step == "closed":
    sys.stderr.write('Error: block target "%%s" not found\\n' %% block)
    sys.exit(3)
if step == "fail":
    sys.stderr.write("Error: server went away\\n")
    sys.exit(1)
if step == "garbage":
    print("not json")
    sys.exit(0)
print(json.dumps({"records": step}))
""" % sys.executable


def case(name: str):
    def wrap(fn):
        try:
            fn()
        except AssertionError as error:
            FAILED.append(name)
            print(f"  NG   {name}: {error}")
        except Exception:  # noqa: BLE001 - a crashing case is a failing case
            FAILED.append(name)
            print(f"  NG   {name}: crashed\n{traceback.format_exc()}")
        else:
            print(f"  ok   {name}")
        return fn
    return wrap


# ---------------------------------------------------------------- scaffolding

def rec(state: str, msg: str | None = None, **extra) -> dict:
    record = {"state": state, "app": "claude-code", "updated_at": "2026-01-10T12:00:00Z", **extra}
    if msg is not None:
        record["msg"] = msg
    return record


WORKING = [rec("working")]
DONE = [rec("done", "turn ended")]
BLOCKED = [rec("blocked", "answer: which one? (a, b)", kind="question")]
ERROR = [rec("error", "API error")]
IDLE = [rec("idle")]
EMPTY: list = []


class Fake:
    def __init__(self, **blocks: list):
        _counter[0] += 1
        base = ROOT / f"fake{_counter[0]}"
        base.mkdir()
        self.rex = base / "rex"
        self.rex.write_text(FAKE_REX)
        self.rex.chmod(0o755)
        self.script = base / "script.json"
        self.script.write_text(json.dumps(blocks))

    def run(self, *argv: str, program: str | None = None) -> subprocess.CompletedProcess:
        env = {**os.environ, "PLUMB_REX": program or str(self.rex), "FAKE_REX_SCRIPT": str(self.script)}
        return subprocess.run([sys.executable, "-B", str(SCRIPT), *argv], capture_output=True, text=True, env=env, timeout=60)

    def wait(self, *argv: str) -> subprocess.CompletedProcess:
        # The default --for only keeps a broken command from hanging the suite.
        limit = [] if "--for" in argv else ["--for", "30"]
        return self.run("wait", *argv, "--interval", "0.2", *limit)

    def calls(self, block: str) -> int:
        path = Path(f"{self.script}.{block}.calls")
        return int(path.read_text()) if path.exists() else 0


def rows(done: subprocess.CompletedProcess) -> list[dict]:
    return [json.loads(line) for line in done.stdout.splitlines()]


# ---------------------------------------------------------------- wait

@case("wait: done right away is exit 0, one line, nothing else")
def _():
    fake = Fake(a=[DONE])
    out = fake.wait("a")
    assert out.returncode == 0 and out.stdout == "a\tdone\t\tturn ended\n" and out.stderr == "", out
    assert fake.calls("a") == 1, fake.calls("a")


@case("wait: blocked right away is exit 10 and the msg is printed")
def _():
    out = Fake(a=[BLOCKED]).wait("a")
    assert out.returncode == 10 and out.stdout == "a\tblocked\tquestion\tanswer: which one? (a, b)\n", out


@case("wait: a closed block is exit 3")
def _():
    out = Fake(a=["closed"]).wait("a")
    assert out.returncode == 3 and out.stdout == "a\tclosed\t\t\n" and out.stderr == "", out


@case("wait: a background-task record with an id is ignored; the record with an empty id decides")
def _():
    task = rec("done", "task finished", id="bg-1", title="tests")
    fake = Fake(a=[[task, rec("working", id="")], [rec("working", id="bg-2"), rec("blocked", "your turn", id="")]])
    out = fake.wait("a")
    assert out.returncode == 10 and out.stdout == "a\tblocked\t\tyour turn\n" and fake.calls("a") == 2, (out, fake.calls("a"))


@case("wait: no agent record and an unknown state keep waiting until a later done")
def _():
    fake = Fake(a=[EMPTY, [rec("done", id="bg-1")], [rec("resting")], DONE])
    out = fake.wait("a")
    assert out.returncode == 0 and out.stdout == "a\tdone\t\tturn ended\n" and fake.calls("a") == 4, (out, fake.calls("a"))


@case("wait --fresh: done and blocked are ignored until working has been seen")
def _():
    fake = Fake(a=[DONE, BLOCKED, DONE, WORKING, DONE])
    out = fake.wait("a", "--fresh", "--json")
    assert out.returncode == 0 and fake.calls("a") == 5, (out, fake.calls("a"))
    assert rows(out) == [{"block": "a", "state": "done", "kind": None, "msg": "turn ended", "seen_working": True}], out.stdout


@case("wait --fresh: closed counts without working")
def _():
    out = Fake(a=["closed"]).wait("a", "--fresh", "--json")
    assert out.returncode == 3 and rows(out) == [{"block": "a", "state": "closed", "kind": None, "msg": None, "seen_working": False}], out


@case("wait --fresh: working seen on one block does not count for another")
def _():
    fake = Fake(a=[DONE], b=[WORKING, WORKING, DONE])
    out = fake.wait("a", "b", "--fresh")
    assert out.returncode == 0 and out.stdout == "b\tdone\t\tturn ended\n", out


@case("wait: of two blocks the first to settle returns, alone")
def _():
    fake = Fake(a=[WORKING, WORKING, WORKING, DONE], b=[WORKING, BLOCKED])
    out = fake.wait("a", "b")
    assert out.returncode == 10 and out.stdout == "b\tblocked\tquestion\tanswer: which one? (a, b)\n", out
    assert fake.calls("a") == 2 and fake.calls("b") == 2, (fake.calls("a"), fake.calls("b"))


@case("wait: error settles with exit 11")
def _():
    fake = Fake(a=[ERROR])
    out = fake.wait("a")
    assert out.returncode == 11 and out.stdout == "a\terror\t\tAPI error\n" and out.stderr == "" and fake.calls("a") == 1, out


@case("wait --fresh: error is held until working has been seen; one that stays ends at --for")
def _():
    fake = Fake(a=[ERROR, ERROR, WORKING, ERROR])
    out = fake.wait("a", "--fresh")
    assert out.returncode == 11 and out.stdout == "a\terror\t\tAPI error\n" and fake.calls("a") == 4, (out, fake.calls("a"))
    out = Fake(a=[ERROR]).wait("a", "--fresh", "--for", "0.5")
    assert out.returncode == 124 and out.stdout == "a\terror\t\tAPI error\n" and out.stderr == "", out


@case("wait: a blocked record's kind is printed, in text and in JSON")
def _():
    for kind in ("permission", "question", "auth"):
        out = Fake(a=[[rec("blocked", "may I?", kind=kind)]]).wait("a")
        assert out.returncode == 10 and out.stdout == f"a\tblocked\t{kind}\tmay I?\n", out
    out = Fake(a=[[rec("blocked", kind="auth")]]).wait("a", "--json")
    assert out.returncode == 10 and rows(out) == [{"block": "a", "state": "blocked", "kind": "auth", "msg": None, "seen_working": False}], out


@case("wait: idle and an unknown state, treated as idle, keep waiting; neither counts as working for --fresh")
def _():
    fake = Fake(a=[IDLE, [rec("resting")], DONE])
    out = fake.wait("a")
    assert out.returncode == 0 and fake.calls("a") == 3, (out, fake.calls("a"))
    for state in (IDLE, [rec("resting")]):
        out = Fake(a=[state]).wait("a", "--for", "0.3")
        assert out.returncode == 124, out
        out = Fake(a=[state, DONE]).wait("a", "--fresh", "--for", "0.7")
        assert out.returncode == 124, out


@case("wait: settled at the same poll, closed beats error beats blocked beats done, all printed in argument order")
def _():
    out = Fake(a=[DONE], b=[BLOCKED]).wait("a", "b")
    assert out.returncode == 10 and [line.split("\t")[:2] for line in out.stdout.splitlines()] == [["a", "done"], ["b", "blocked"]], out
    out = Fake(a=[BLOCKED], b=["closed"]).wait("a", "b")
    assert out.returncode == 3 and [line.split("\t")[:2] for line in out.stdout.splitlines()] == [["a", "blocked"], ["b", "closed"]], out
    out = Fake(a=[BLOCKED], b=[ERROR]).wait("a", "b")
    assert out.returncode == 11 and len(out.stdout.splitlines()) == 2, out
    out = Fake(a=[DONE], b=["closed"], c=[BLOCKED], d=[WORKING], e=[ERROR]).wait("a", "b", "c", "d", "e")
    assert out.returncode == 3 and [line.split("\t")[0] for line in out.stdout.splitlines()] == ["a", "b", "c", "e"], out


@case("wait --for: exit 124 and every block's current state is printed")
def _():
    fake = Fake(a=[WORKING], b=[EMPTY], c=["fail"])
    started = time.monotonic()
    out = fake.wait("a", "b", "c", "--for", "0.5", "--json")
    assert out.returncode == 124 and time.monotonic() - started >= 0.5 and out.stderr == "", out
    assert [(r["block"], r["state"], r["kind"], r["msg"], r["seen_working"]) for r in rows(out)] == [
        ("a", "working", None, None, True), ("b", "none", None, None, False), ("c", "unknown", None, None, False)], out.stdout
    assert fake.calls("a") >= 2, fake.calls("a")
    out = Fake(a=[DONE]).wait("a", "--fresh", "--for", "0.3")
    assert out.returncode == 124 and out.stdout == "a\tdone\t\tturn ended\n", out


@case("wait --for: once the deadline has passed no further block is read, however many reads hang")
def _():
    fake = Fake(a=[WORKING, "hang"], b=[WORKING, "hang"], c=[WORKING, "hang"])
    out = fake.wait("a", "b", "c", "--for", "3")
    assert out.returncode == 124 and out.stdout == "a\tworking\t\t\nb\tworking\t\t\nc\tworking\t\t\n" and out.stderr == "", out
    assert [fake.calls(block) for block in "abc"] == [2, 1, 1], [fake.calls(block) for block in "abc"]
    # The first round reads every block even when --for has already run out.
    fake = Fake(a=[WORKING], b=[DONE])
    out = fake.wait("a", "b", "--for", "0")
    assert out.returncode == 0 and out.stdout == "b\tdone\t\tturn ended\n", out


@case("a state the program itself calls closed, none or unknown is an unknown value: printed as is, waited past")
def _():
    reported = [[rec("closed")], [rec("none")], [rec("unknown")]]
    fake = Fake(a=reported + [DONE])
    out = fake.wait("a")
    assert out.returncode == 0 and out.stdout == "a\tdone\t\tturn ended\n" and fake.calls("a") == 4, (out, fake.calls("a"))
    out = Fake(a=[[rec("closed", "bye")]]).wait("a", "--for", "0.3")
    assert out.returncode == 124 and out.stdout == "a\tclosed\t\tbye\n", out
    out = Fake(a=[reported[0]], b=[reported[1]], c=[reported[2]]).run("status", "a", "b", "c")
    assert out.returncode == 0 and out.stdout == "a\tclosed\t\t\nb\tnone\t\t\nc\tunknown\t\t\n", out


@case("wait: five consecutive failures are exit 1, naming the block and rex's stderr")
def _():
    fake = Fake(a=["fail"], b=[WORKING])
    out = fake.wait("a", "b")
    assert out.returncode == 1 and out.stdout == "" and fake.calls("a") == 5, (out, fake.calls("a"))
    assert "a:" in out.stderr and "server went away" in out.stderr, out.stderr
    out = Fake(a=["garbage"]).wait("a")
    assert out.returncode == 1 and out.stdout == "" and "no records" in out.stderr, out


@case("wait: four failures then done is exit 0, and a success resets the count")
def _():
    out = Fake(a=["fail"] * 4 + [DONE]).wait("a")
    assert out.returncode == 0 and out.stdout == "a\tdone\t\tturn ended\n" and out.stderr == "", out
    fake = Fake(a=["fail"] * 4 + [WORKING] + ["fail"] * 4 + [DONE])
    out = fake.wait("a")
    assert out.returncode == 0 and fake.calls("a") == 10, (out, fake.calls("a"))


# ---------------------------------------------------------------- status

@case("status: one line per block in argument order, none for no agent record, msg kept on one line")
def _():
    fake = Fake(a=[[rec("blocked", "two\nlines\there", kind="permission")]], b=[EMPTY], c=[[rec("working", id="bg-1")]], d=[WORKING])
    out = fake.run("status", "d", "a", "b", "c")
    assert out.returncode == 0 and out.stderr == "", out
    assert out.stdout == "d\tworking\t\t\na\tblocked\tpermission\ttwo lines here\nb\tnone\t\t\nc\tnone\t\t\n", repr(out.stdout)


@case("status --json: block, state, kind and msg only, kind and msg null when absent")
def _():
    out = Fake(a=[DONE], b=[EMPTY], c=[BLOCKED], d=[[rec("resting")]]).run("status", "a", "b", "c", "d", "--json")
    assert out.returncode == 0 and rows(out) == [
        {"block": "a", "state": "done", "kind": None, "msg": "turn ended"},
        {"block": "b", "state": "none", "kind": None, "msg": None},
        {"block": "c", "state": "blocked", "kind": "question", "msg": "answer: which one? (a, b)"},
        {"block": "d", "state": "resting", "kind": None, "msg": None}], out


@case("status: exit 3 when any block is closed, 1 on another failure with the block and rex's stderr")
def _():
    out = Fake(a=["closed"], b=[DONE]).run("status", "a", "b")
    assert out.returncode == 3 and out.stdout == "a\tclosed\t\t\nb\tdone\t\tturn ended\n", out
    out = Fake(a=["fail"], b=[DONE]).run("status", "a", "b")
    assert out.returncode == 1 and out.stdout == "b\tdone\t\tturn ended\n", out
    assert "a:" in out.stderr and "server went away" in out.stderr, out.stderr
    out = Fake(a=["fail"], b=["closed"]).run("status", "a", "b")
    assert out.returncode == 3 and "server went away" in out.stderr, out


# ---------------------------------------------------------------- the command

@case("command: rex missing is exit 127, through PLUMB_REX and through PATH")
def _():
    fake = Fake(a=[DONE])
    for argv in (["status", "a"], ["wait", "a"]):
        out = fake.run(*argv, program=str(ROOT / "no-such-rex"))
        assert out.returncode == 127 and out.stdout == "" and out.stderr == "plumb-pane: rex not found\n", out
        empty = {k: v for k, v in os.environ.items() if k != "PLUMB_REX"}
        empty["PATH"] = str(ROOT / "empty-path")
        out = subprocess.run([sys.executable, "-B", str(SCRIPT), *argv], capture_output=True, text=True, env=empty, timeout=60)
        assert out.returncode == 127 and out.stdout == "" and out.stderr == "plumb-pane: rex not found\n", out


@case("command: a bad command line is exit 2")
def _():
    fake = Fake(a=[DONE])
    for bad in ([], ["status"], ["wait"], ["wait", "a", "--interval", "0.1"], ["wait", "a", "--interval", "nan"],
                ["wait", "a", "--for", "soon"], ["wait", "a", "--for", "-1"], ["status", "a", "--fresh"]):
        out = fake.run(*bad)
        assert out.returncode == 2 and out.stdout == "" and "usage" in out.stderr and "Traceback" not in out.stderr, (bad, out)
    assert fake.calls("a") == 0


@case("command: the wrapper runs the script and resolves a symlink")
def _():
    fake = Fake(a=[DONE])
    link = fake.rex.parent / "plumb-pane"
    link.symlink_to(BIN)
    out = subprocess.run([str(link), "status", "a"], capture_output=True, text=True, timeout=60,
                         env={**os.environ, "PLUMB_REX": str(fake.rex), "FAKE_REX_SCRIPT": str(fake.script)})
    assert out.returncode == 0 and out.stdout == "a\tdone\t\tturn ended\n" and os.access(BIN, os.X_OK), out


shutil.rmtree(ROOT, ignore_errors=True)
if FAILED:
    print(f"\n{len(FAILED)} case(s) failed")
    sys.exit(1)
print("\nall cases ok")
