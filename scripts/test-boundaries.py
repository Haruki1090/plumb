#!/usr/bin/env python3
"""Regression suite for plumb-boundaries (scripts/plumb-boundaries.py).

    python3 -B scripts/test-boundaries.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
BIN = PLUGIN / "bin" / "plumb-boundaries"
ROOT = Path(tempfile.mkdtemp(prefix="plumb-boundaries-test-"))
REPO = ROOT / "repo"
FAILED: list[str] = []


def run(*args: str) -> tuple[int, str, str]:
    done = subprocess.run([str(BIN), *args], cwd=REPO, capture_output=True, text=True)
    return done.returncode, done.stdout.strip(), done.stderr.strip()


def write_file(rel: str, content: str) -> None:
    target = REPO / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def write_contract(body: str) -> None:
    write_file(".plumb/project.toml", "schema = 1\n" + body + "\n")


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

    # 1. Absent contract skips cleanly
    code, out, err = run("report")
    check("absent contract skips", (code, out, err) == (0, "skip: no boundaries", ""), repr((code, out, err)))

    # 2. Clean repo passes enforce
    write_file("core/src/a.ts", "import { b } from './b.ts';\nexport const x = b;\n")
    write_file("web/src/app.ts", "import { x } from '../../core/src/a.ts';\nexport const y = x;\n")
    write_contract("""
[boundaries]
mode = "enforce"

[[boundaries.rule]]
id = "core-no-web"
from = "core/src/**/*.ts"
forbid = ["web/**"]
hint = "Move shared code into core/src/"

[[boundaries.rule]]
id = "no-key-in-log"
from = ["web/src/**/*.ts", "core/src/**/*.ts"]
forbid_patterns = ['console\\.log\\([^\\n]*#k=']
""")
    code, out, err = run("report", "--json")
    data = json.loads(out) if out else {}
    check("clean repo passes enforce", code == 0 and data.get("outcome") == "clean" and data.get("scanned") == 2, out)

    # 3. Illegal import is caught in enforce mode
    write_file("core/src/bad.ts", "import { y } from '../../web/src/app.ts';\nexport const z = y;\n")
    code, out, err = run("report", "--json")
    data = json.loads(out) if out else {}
    check("forbidden relative import fails enforce and includes hint",
          code == 1 and data.get("outcome") == "findings" and data["counts"]["core-no-web"] == 1
          and data["findings"][0].get("hint") == "Move shared code into core/src/", out)

    # 4. Forbidden leak pattern is caught in code, ignored in comments
    write_file("web/src/comment-ok.ts", "// Never do console.log('url#k=' + secret);\nexport const safe = 1;\n")
    write_file("web/src/leak.ts", "console.log('url#k=' + secret);\n")
    code, out, err = run("report", "--json")
    data = json.loads(out) if out else {}
    check("forbid_patterns catches secret log in code and ignores comments",
          code == 1 and data["counts"]["no-key-in-log"] == 1 and data["counts"]["core-no-web"] == 1, out)

    # 5. Report mode exits 0 even with findings
    write_contract("""
[boundaries]
mode = "report"

[[boundaries.rule]]
id = "core-no-web"
from = "core/src/**/*.ts"
forbid = ["web/**"]
hint = "Move shared code into core/src/"
""")
    code, out, err = run("report")
    check("report mode exits 0 with findings", code == 0 and "core-no-web\tcore/src/bad.ts:1" in out, repr((code, out, err)))

    # 6. Off mode skips
    write_contract('[boundaries]\nmode = "off"')
    code, out, err = run("report")
    check("off mode skips", (code, out, err) == (0, "skip: boundaries off", ""), repr((code, out, err)))

    # 7. Invalid rule (neither forbid nor forbid_patterns) exits 2
    write_contract('[boundaries]\nmode = "enforce"\n[[boundaries.rule]]\nid = "empty"\nfrom = "core/**"')
    code, out, err = run("report")
    check("invalid boundary rule fails closed with exit 2", code == 2 and "boundaries.rule[0]" in err, repr((code, out, err)))

    shutil.rmtree(ROOT, ignore_errors=True)
    print(f"{len(FAILED)} NG" if FAILED else "all ok")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
