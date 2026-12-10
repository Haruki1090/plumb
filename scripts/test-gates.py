#!/usr/bin/env python3
"""Regression suite for plumb-gates (scripts/plumb-gates.py).

    python3 -B scripts/test-gates.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
BIN = PLUGIN / "bin" / "plumb-gates"
ROOT = Path(tempfile.mkdtemp(prefix="plumb-gates-test-"))
REPO = ROOT / "repo"
FAILED: list[str] = []


def run(*args: str) -> tuple[int, str, str]:
    done = subprocess.run([str(BIN), *args], cwd=REPO, capture_output=True, text=True)
    return done.returncode, done.stdout.strip(), done.stderr.strip()


def write_contract(body: str) -> None:
    (REPO / ".plumb").mkdir(exist_ok=True)
    (REPO / ".plumb" / "project.toml").write_text("schema = 1\n" + body + "\n", encoding="utf-8")


def check(name: str, ok: bool, detail: str = "") -> None:
    if ok:
        print(f"  ok   {name}")
    else:
        print(f"  NG   {name}: {detail}")
        FAILED.append(name)


def main() -> int:
    try:
        import tomllib  # noqa: F401
    except ImportError:
        print("skip: this python3 has no tomllib")
        return 0

    REPO.mkdir()
    subprocess.run(["git", "init", "-q", str(REPO)], check=True)

    # 1. Absent contract -> skip, exit 0
    code, out, err = run("list")
    check("absent contract skips cleanly", (code, out, err) == (0, "skip: no gates", ""), repr((code, out, err)))

    # 2. Configured gates: list and dry-run
    write_contract('[gates]\nfast = "echo fast-ok"\nstatic = "echo static-ok"\nfull = "echo full-ok"')
    code, out, err = run("list")
    check("list prints configured gates", code == 0 and "fast\techo fast-ok" in out and "full\techo full-ok" in out, repr((code, out, err)))

    code, out, err = run("list", "--json")
    data = json.loads(out) if out else {}
    check("list --json returns set outcome", code == 0 and data.get("outcome") == "set" and data["gates"]["static"] == "echo static-ok", out)

    code, out, err = run("run", "fast")
    check("run fast executes command and passes", code == 0 and "fast-ok" in out, repr((code, out, err)))

    code, out, err = run("run", "all", "--json")
    data = json.loads(out) if out else {}
    check("run all executes static then full in order",
          code == 0 and data.get("outcome") == "passed" and [r["gate"] for r in data.get("results", [])] == ["static", "full"], out)

    # 3. Failing gate returns exit 1 and stops `all`
    write_contract('[gates]\nstatic = "exit 1"\nfull = "echo should-not-run"')
    code, out, err = run("run", "all", "--json")
    data = json.loads(out) if out else {}
    check("failing gate exits 1 and halts remaining gates",
          code == 1 and data.get("outcome") == "failed" and len(data.get("results", [])) == 1, repr((code, out, err)))

    # 4. Missing explicitly requested gate exits 2
    code, out, err = run("run", "mutation")
    check("unconfigured gate exits 2", code == 2 and "missing gate 'mutation'" in err, repr((code, out, err)))

    # 5. Invalid contract fails closed with exit 2
    write_contract('[gates]\nfast = ""')
    code, out, err = run("list")
    check("invalid empty gate command exits 2", code == 2 and "gates.fast" in err, repr((code, out, err)))

    shutil.rmtree(ROOT, ignore_errors=True)
    print(f"{len(FAILED)} NG" if FAILED else "all ok")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
