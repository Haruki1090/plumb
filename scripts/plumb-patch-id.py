#!/usr/bin/env python3
"""Compare two patches by stable `git patch-id` so clean rebases keep verified verdicts.

    plumb-patch-id --base-a <rev> --a <rev> --base-b <rev> --b <rev> [--repo DIR] [--json]

Exits:
  0  same patch-id (clean rebase did not alter the patch)
  1  different patch-id (the patch changed; re-verify)
  2  usage or git error (fail closed)
"""
from __future__ import annotations

import json
import subprocess
import sys

USAGE = """usage: plumb-patch-id --base-a <rev> --a <rev> --base-b <rev> --b <rev> [--repo DIR] [--json]

Computes `git diff <base>..<head> | git patch-id --stable` for both sides and compares them.

Exit status:
  0  same     patch-ids match
  1  changed  patch-ids differ (or one side is empty while the other is not)
  2  error    usage or git failure
"""


def compute_patch_id(repo: str | None, base: str, head: str) -> str:
    cmd_prefix = ["git", "-C", repo] if repo else ["git"]
    diff = subprocess.run(
        [*cmd_prefix, "diff", "--binary", f"{base}..{head}"],
        capture_output=True,
    )
    if diff.returncode != 0:
        msg = diff.stderr.decode("utf-8", errors="replace").strip() or f"git diff {base}..{head} failed"
        raise RuntimeError(msg)
    if not diff.stdout.strip():
        return "empty"
    pid = subprocess.run(
        [*cmd_prefix, "patch-id", "--stable"],
        input=diff.stdout,
        capture_output=True,
    )
    if pid.returncode != 0:
        msg = pid.stderr.decode("utf-8", errors="replace").strip() or "git patch-id failed"
        raise RuntimeError(msg)
    line = pid.stdout.decode("utf-8", errors="replace").strip()
    if not line:
        return "empty"
    return line.split()[0]


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        sys.stdout.write(USAGE)
        return 0

    opts: dict[str, str | None] = {"base_a": None, "a": None, "base_b": None, "b": None, "repo": None}
    as_json = False
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("-h", "--help"):
            sys.stdout.write(USAGE)
            return 0
        elif arg == "--json":
            as_json = True
        elif arg in ("--base-a", "--a", "--base-b", "--b", "--repo"):
            if i + 1 >= len(argv):
                print(f"plumb-patch-id: usage: {arg} requires a value", file=sys.stderr)
                return 2
            opts[arg[2:].replace("-", "_")] = argv[i + 1]
            i += 1
        else:
            print(f"plumb-patch-id: usage: unknown option {arg} (see --help)", file=sys.stderr)
            return 2
        i += 1

    missing = [k for k in ("base_a", "a", "base_b", "b") if not opts[k]]
    if missing:
        print(f"plumb-patch-id: usage: missing required option(s): {', '.join('--' + k.replace('_', '-') for k in missing)}",
              file=sys.stderr)
        return 2

    try:
        id_a = compute_patch_id(opts["repo"], opts["base_a"], opts["a"])
        id_b = compute_patch_id(opts["repo"], opts["base_b"], opts["b"])
    except RuntimeError as error:
        print(f"plumb-patch-id: error: {error}", file=sys.stderr)
        return 2

    same = id_a == id_b
    outcome = "same" if same else "changed"
    if as_json:
        print(json.dumps({"schema": 1, "outcome": outcome, "patch_id_a": id_a, "patch_id_b": id_b}))
    else:
        print(f"{outcome}\t{id_a}\t{id_b}")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
