#!/usr/bin/env python3
"""List and run repository-owned deterministic gates from `.plumb/project.toml` `[gates]`.

    plumb-gates list [--json]
    plumb-gates run <fast|full|static|model|mutation|diff|all> [--dry-run] [--json]

Standard library only (Python 3.11+ with tomllib). Uses the same contract validator as
`plumb-project`, so an invalid contract always exits 2 and never degrades to a silent pass.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ALL_ORDER = ("static", "model", "diff", "full")

USAGE = """usage: plumb-gates list [--json]
       plumb-gates run <fast|full|static|model|mutation|diff|all> [--dry-run] [--json]

Reads deterministic gate commands from `.plumb/project.toml` (`[gates]`).

Outcomes and exit status:
  0  gate(s) passed, listed, or skipped (no contract / no [gates] table on `list`)
  1  a gate command failed
  2  invalid contract, missing requested gate, or usage error
  3  Python 3.11+ (tomllib) is unavailable
"""


def load_project():
    spec = importlib.util.spec_from_file_location("plumb_project_mod", HERE / "plumb-project.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def repo_root() -> str | None:
    done = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if done.returncode != 0:
        return None
    return done.stdout.strip() or None


def load_gates(project) -> tuple[str, dict[str, str], str]:
    """Return (outcome, gates_dict, message). outcome is set|absent|invalid|unavailable."""
    try:
        import tomllib  # noqa: F401
    except ImportError:
        return "unavailable", {}, project.UNAVAILABLE_MESSAGE

    path, problem = project.contract_path()
    if problem:
        return "invalid", {}, f"{project.FILE_LABEL}: {problem}"
    if not os.path.lexists(path):
        return "absent", {}, "no contract file"
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except OSError:
        return "invalid", {}, f"{project.FILE_LABEL}: cannot read the file"
    outcome, doc, message, warnings = project.evaluate(raw)
    if outcome != "set":
        return outcome, {}, message
    for warn in warnings:
        print(f"plumb-gates: warning: unknown key {warn}", file=sys.stderr)
    gates = doc.get("gates")
    if not gates:
        return "absent", {}, "no [gates] table"
    return "set", {k: gates[k] for k in project.GATES_KEYS if k in gates}, ""


def cmd_list(project, as_json: bool) -> int:
    outcome, gates, message = load_gates(project)
    if outcome == "unavailable":
        if as_json:
            print(json.dumps({"schema": 1, "outcome": "unavailable", "gates": {}, "message": message}))
        else:
            print(f"plumb-gates: unavailable: {message}", file=sys.stderr)
        return 3
    if outcome == "invalid":
        if as_json:
            print(json.dumps({"schema": 1, "outcome": "invalid", "gates": {}, "message": message}))
        else:
            print(f"plumb-gates: invalid: {message}", file=sys.stderr)
        return 2
    if outcome == "absent":
        if as_json:
            print(json.dumps({"schema": 1, "outcome": "skip", "gates": {}, "message": message}))
        else:
            print("skip: no gates")
        return 0
    if as_json:
        print(json.dumps({"schema": 1, "outcome": "set", "gates": gates, "message": ""}))
    else:
        for name, cmd in gates.items():
            print(f"{name}\t{cmd}")
    return 0


def cmd_run(project, target: str, dry_run: bool, as_json: bool) -> int:
    valid_targets = set(project.GATES_KEYS) | {"all"}
    if target not in valid_targets:
        print(f"plumb-gates: usage: unknown gate {target!r} (expected one of {', '.join(sorted(valid_targets))})",
              file=sys.stderr)
        return 2

    outcome, gates, message = load_gates(project)
    if outcome == "unavailable":
        print(f"plumb-gates: unavailable: {message}", file=sys.stderr)
        return 3
    if outcome == "invalid":
        print(f"plumb-gates: invalid: {message}", file=sys.stderr)
        return 2
    if outcome == "absent":
        if as_json:
            print(json.dumps({"schema": 1, "outcome": "skip", "results": [], "message": message}))
        else:
            print("skip: no gates")
        return 0

    root = repo_root()
    if not root:
        print("plumb-gates: invalid: cannot locate git repository root", file=sys.stderr)
        return 2

    if target == "all":
        names = [n for n in ALL_ORDER if n in gates]
        if not names:
            names = list(gates.keys())
    else:
        if target not in gates:
            print(f"plumb-gates: missing gate {target!r} in .plumb/project.toml [gates]", file=sys.stderr)
            return 2
        names = [target]

    results = []
    failed = False
    for name in names:
        cmd = gates[name]
        if dry_run:
            results.append({"gate": name, "command": cmd, "exit_code": 0, "duration_ms": 0, "dry_run": True})
            if not as_json:
                print(f"[dry-run] {name}: {cmd}")
            continue
        start = time.monotonic()
        if not as_json:
            print(f"==> gate:{name}  ({cmd})", flush=True)
            done = subprocess.run(["bash", "-lc", cmd], cwd=root)
        else:
            done = subprocess.run(["bash", "-lc", cmd], cwd=root, capture_output=True, text=True)
        elapsed_ms = int((time.monotonic() - start) * 1000)
        entry = {
            "gate": name,
            "command": cmd,
            "exit_code": done.returncode,
            "duration_ms": elapsed_ms,
        }
        results.append(entry)
        if done.returncode != 0:
            failed = True
            if not as_json:
                print(f"FAIL gate:{name} (exit {done.returncode}, {elapsed_ms}ms)", file=sys.stderr)
            break
        if not as_json:
            print(f"ok   gate:{name} ({elapsed_ms}ms)")

    if as_json:
        print(json.dumps({
            "schema": 1,
            "outcome": "failed" if failed else "passed",
            "results": results,
        }))
    return 1 if failed else 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        sys.stdout.write(USAGE)
        return 0

    project = load_project()
    sub = argv[0]
    rest = argv[1:]
    as_json = False
    dry_run = False
    positional: list[str] = []
    for arg in rest:
        if arg in ("-h", "--help"):
            sys.stdout.write(USAGE)
            return 0
        elif arg == "--json":
            as_json = True
        elif arg == "--dry-run":
            dry_run = True
        elif arg.startswith("-"):
            print(f"plumb-gates: usage: unknown option {arg} (see --help)", file=sys.stderr)
            return 2
        else:
            positional.append(arg)

    if sub == "list":
        if positional or dry_run:
            print("plumb-gates: usage: list takes only --json (see --help)", file=sys.stderr)
            return 2
        return cmd_list(project, as_json)
    if sub == "run":
        if len(positional) != 1:
            print("plumb-gates: usage: run requires one gate name (see --help)", file=sys.stderr)
            return 2
        return cmd_run(project, positional[0], dry_run, as_json)

    print(f"plumb-gates: usage: unknown subcommand {sub!r} (see --help)", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
