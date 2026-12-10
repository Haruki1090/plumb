#!/usr/bin/env python3
"""Regression suite for plumb-patch-id (scripts/plumb-patch-id.py).

    python3 -B scripts/test-patch-id.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
BIN = PLUGIN / "bin" / "plumb-patch-id"
ROOT = Path(tempfile.mkdtemp(prefix="plumb-patch-id-test-"))
REPO = ROOT / "repo"
FAILED: list[str] = []


def git(*args: str) -> str:
    done = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def run(*args: str) -> tuple[int, str, str]:
    done = subprocess.run([str(BIN), "--repo", str(REPO), *args], capture_output=True, text=True)
    return done.returncode, done.stdout.strip(), done.stderr.strip()


def check(name: str, ok: bool, detail: str = "") -> None:
    if ok:
        print(f"  ok   {name}")
    else:
        print(f"  NG   {name}: {detail}")
        FAILED.append(name)


def main() -> int:
    REPO.mkdir()
    git("init", "-q", "-b", "main")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test")

    (REPO / "a.txt").write_text("one\n", encoding="utf-8")
    (REPO / "b.txt").write_text("base\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-q", "-m", "base")
    base1 = git("rev-parse", "HEAD")

    # Feature branch commit
    git("checkout", "-q", "-b", "feat")
    (REPO / "a.txt").write_text("one\ntwo\n", encoding="utf-8")
    git("commit", "-q", "-am", "feat")
    head1 = git("rev-parse", "HEAD")

    # Unrelated commit on main, then clean rebase of feat onto main
    git("checkout", "-q", "main")
    (REPO / "b.txt").write_text("base\nunrelated\n", encoding="utf-8")
    git("commit", "-q", "-am", "unrelated on main")
    base2 = git("rev-parse", "HEAD")

    git("checkout", "-q", "feat")
    git("rebase", "-q", "main")
    head2 = git("rev-parse", "HEAD")
    assert head1 != head2

    code, out, err = run("--base-a", base1, "--a", head1, "--base-b", base2, "--b", head2, "--json")
    data = json.loads(out) if out else {}
    check("clean rebase onto unrelated trunk keeps identical patch-id",
          code == 0 and data.get("outcome") == "same" and data["patch_id_a"] == data["patch_id_b"], repr((code, out, err)))

    # Modify the patch -> patch-id must change
    (REPO / "a.txt").write_text("one\ntwo\nthree\n", encoding="utf-8")
    git("commit", "-q", "-am", "edit patch")
    head3 = git("rev-parse", "HEAD")

    code, out, err = run("--base-a", base1, "--a", head1, "--base-b", base2, "--b", head3)
    check("modified patch exits 1 with changed", code == 1 and out.startswith("changed\t"), repr((code, out, err)))

    # Invalid revision fails closed with exit 2
    code, out, err = run("--base-a", "no-such-ref", "--a", head1, "--base-b", base2, "--b", head2)
    check("invalid revision fails closed with exit 2", code == 2 and "error:" in err, repr((code, out, err)))

    shutil.rmtree(ROOT, ignore_errors=True)
    print(f"{len(FAILED)} NG" if FAILED else "all ok")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
