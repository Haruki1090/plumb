#!/usr/bin/env python3
"""plumb-pane: the state of an agent running in a Rex block, and a wait on it.

    plumb-pane status BLOCK... [--json]
    plumb-pane wait BLOCK... [--fresh] [--for SECONDS] [--interval SECONDS] [--json]

`rex wait` returns only when a process exits, and a lane running an interactive agent stays open. Rex also
reports the agent's own state (`rex do -b BLOCK com.superlogical.terminal.program_status`); this reads it.
The record with no `id` (or an empty one) is the agent; records with an `id` are its background tasks and
are ignored. State is the agent record's `state`, `none` without such a record, `closed` when rex exits 3.
The program reports `idle`, `working`, `done`, `blocked` (waiting for the user) or `error`; an unknown value
(a reported `closed`, `none` or `unknown` too: only rex's exit 3 closes a block) is printed as it came and
treated as `idle`. A `blocked` record may carry `kind` (`permission`, `question`, `auth`).

`status` prints `<block>\\t<state>\\t<kind>\\t<msg>` per block, in argument order, a field empty when absent
(`--json`: one object per line with `block`, `state`, `kind`, `msg`, null when absent). Exit 0; 3 when any
block is closed; 1 on any other rex failure.

`wait` polls every --interval seconds (default 2, minimum 0.2) until any block settles: `done`, `blocked`,
`error` or `closed`; `idle`, `none` and unknown values keep it waiting. With --fresh, `done`, `blocked` and
`error` count only after this wait has seen the block `working` (use it right after sending input; `closed`
always counts). A block whose `error` stays without `working` ever being seen therefore never settles such a
wait: give --for to get out of it. Every block that settled at that poll gets a line (`--json` adds
`seen_working`).
Exit 0 for `done`, 10 for `blocked`, 11 for `error`, 3 for `closed`; when several settle at once the order is
closed, error, blocked, done. 124 when --for runs out, after printing every block's last read state
(`unknown` for a block rex never answered for). The first round reads every block; after it no read starts
past the deadline, and the last check starts just before it. A check started by the deadline counts even
when it answers at or after it: `done` seen then is exit 0, not 124. A rex failure other than exit 3 is
retried; 5 in a row for one block exit 1.

The rex program is $PLUMB_REX when set, else `rex` on PATH; when it cannot be run, exit 127. A state is
display, not evidence. Nothing else goes to stdout. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
from typing import NamedTuple

ACTION = "com.superlogical.terminal.program_status"
DEFAULT_INTERVAL = 2.0
MIN_INTERVAL = 0.2
MAX_FAILURES = 5
CALL_TIMEOUT = 30.0
# How long before the --for deadline the last round wakes, so that its check still starts by it.
LAST_CHECK_LEAD = 0.1
EXIT_CLOSED = 3
EXIT_BLOCKED = 10
EXIT_ERROR = 11
EXIT_TIMEOUT = 124
EXIT_NO_REX = 127
# Most urgent first. `closed` is rex's answer about the block; the others are states the program reports.
URGENCY = (("closed", EXIT_CLOSED), ("error", EXIT_ERROR), ("blocked", EXIT_BLOCKED), ("done", 0))
# The states an earlier turn can leave behind, which --fresh therefore holds back.
HELD_BY_FRESH = ("done", "blocked", "error")
CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]+")


class RexMissing(Exception):
    """The rex program cannot be run at all."""


class Reading(NamedTuple):
    """One read of a block. state is None when rex failed for another reason than a missing block."""
    state: str | None
    kind: str | None = None
    msg: str | None = None
    error: str = ""
    closed: bool = False  # rex says there is no such block; a program reporting "closed" does not set it

    def settles_as(self) -> str | None:
        """The URGENCY name this reading settles a wait with, or None to keep waiting."""
        if self.closed:
            return "closed"
        return self.state if self.state in HELD_BY_FRESH else None


def flat(text: str) -> str:
    """One line, no tabs: a field of the plain output must not break the line or the columns."""
    return CONTROL.sub(" ", text).strip()


def agent_record(records: list) -> dict | None:
    for record in records:
        if isinstance(record, dict) and not record.get("id"):
            return record
    return None


def text_field(record: dict, key: str) -> str | None:
    value = record.get(key)
    return value if isinstance(value, str) else None


def read_block(block: str, timeout: float = CALL_TIMEOUT) -> Reading:
    program = os.environ.get("PLUMB_REX") or "rex"
    try:
        done = subprocess.run([program, "do", "-b", block, ACTION], capture_output=True, text=True,
                              errors="replace", stdin=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired:
        return Reading(None, error=f"rex did not answer within {timeout:g}s")
    except OSError as error:
        raise RexMissing(str(error)) from error
    if done.returncode == EXIT_CLOSED:
        return Reading("closed", closed=True)
    if done.returncode != 0:
        return Reading(None, error=done.stderr.strip() or f"rex exited {done.returncode}")
    try:
        records = json.loads(done.stdout)["records"]
        if not isinstance(records, list):
            raise TypeError("records is not a list")
    except (ValueError, KeyError, TypeError):
        return Reading(None, error=f"rex printed no records: {done.stdout.strip()[:200]!r}")
    record = agent_record(records)
    if record is None:
        return Reading("none")
    return Reading(text_field(record, "state") or "none", text_field(record, "kind"), text_field(record, "msg"))


def emit(block: str, reading: Reading, as_json: bool, seen_working: bool | None = None) -> None:
    if as_json:
        row = {"block": block, "state": reading.state, "kind": reading.kind, "msg": reading.msg}
        if seen_working is not None:
            row["seen_working"] = seen_working
        print(json.dumps(row, ensure_ascii=False), flush=True)
    else:
        print("\t".join([block, flat(reading.state or ""), flat(reading.kind or ""), flat(reading.msg or "")]), flush=True)


def complain(block: str, error: str) -> None:
    print(f"plumb-pane: {block}: {error}", file=sys.stderr)


def status(blocks: list[str], as_json: bool) -> int:
    failed = closed = False
    for block in blocks:
        reading = read_block(block)
        if reading.state is None:
            complain(block, reading.error)
            failed = True
            continue
        closed = closed or reading.closed
        emit(block, reading, as_json)
    # A closed block is a definite answer; it outranks a read that failed.
    return EXIT_CLOSED if closed else 1 if failed else 0


def wait(blocks: list[str], fresh: bool, limit: float | None, interval: float, as_json: bool) -> int:
    deadline = None if limit is None else time.monotonic() + limit
    blocks = list(dict.fromkeys(blocks))
    seen_working = dict.fromkeys(blocks, False)
    failures = dict.fromkeys(blocks, 0)
    last: dict[str, Reading] = {}
    first = True
    while True:
        settled, broken = [], []
        for block in blocks:
            timeout = CALL_TIMEOUT
            if deadline is not None:
                if not first and time.monotonic() > deadline:
                    break
                # A hung rex must not carry the wait far past --for; a read still gets a second to answer.
                timeout = min(CALL_TIMEOUT, max(1.0, deadline - time.monotonic()))
            reading = read_block(block, timeout)
            if reading.state is None:
                failures[block] += 1
                if failures[block] >= MAX_FAILURES:
                    broken.append((block, reading.error))
                continue
            failures[block] = 0
            last[block] = reading
            if reading.state == "working":
                seen_working[block] = True
            name = reading.settles_as()
            held = fresh and not seen_working[block] and name in HELD_BY_FRESH
            if name is not None and not held:
                settled.append((block, reading))
        first = False
        for block, reading in settled:
            emit(block, reading, as_json, seen_working[block])
        for block, error in broken:
            complain(block, f"rex failed {MAX_FAILURES} times in a row: {error}")
        if settled:
            names = {reading.settles_as() for _, reading in settled}
            return next(code for name, code in URGENCY if name in names)
        if broken:
            return 1
        if deadline is not None and time.monotonic() >= deadline:
            for block in blocks:
                # `unknown`: rex has not answered for this block even once.
                emit(block, last.get(block, Reading("unknown")), as_json, seen_working[block])
            return EXIT_TIMEOUT
        pause = interval
        if deadline is not None:
            left = max(0.0, deadline - time.monotonic())
            pause = min(interval, left - LAST_CHECK_LEAD if left > LAST_CHECK_LEAD else left)
        time.sleep(pause)


def seconds(minimum: float):
    def parse(text: str) -> float:
        try:
            value = float(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"not a number: {text!r}") from None
        if not math.isfinite(value) or value < minimum:
            raise argparse.ArgumentTypeError(f"must be at least {minimum:g}")
        return value
    return parse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="plumb-pane", description="The state of an agent in a Rex block, and a wait on it.")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("status", help="print each block's agent state")
    two = commands.add_parser("wait", help="return when any block settles (done, blocked, error, closed)")
    for sub in (one, two):
        sub.add_argument("blocks", nargs="+", metavar="BLOCK")
        sub.add_argument("--json", action="store_true", help="one JSON object per line")
    two.add_argument("--fresh", action="store_true", help="count done, blocked and error only after working was seen")
    two.add_argument("--for", dest="limit", type=seconds(0.0), metavar="SECONDS", help="give up after this long (exit 124)")
    two.add_argument("--interval", type=seconds(MIN_INTERVAL), default=DEFAULT_INTERVAL, metavar="SECONDS",
                     help=f"poll interval (default {DEFAULT_INTERVAL:g}, minimum {MIN_INTERVAL:g})")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "status":
            return status(args.blocks, args.json)
        return wait(args.blocks, args.fresh, args.limit, args.interval, args.json)
    except RexMissing:
        print("plumb-pane: rex not found", file=sys.stderr)
        return EXIT_NO_REX
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
