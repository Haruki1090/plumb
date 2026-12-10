#!/usr/bin/env python3
"""Regression suite for `plumb-contract-init` (scripts/plumb-contract-init.py).

    python3 -B scripts/test-contract-init.py

One `ok` / `NG` line per case; exit 1 when any case is NG. Standard library only, no network.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parent
WRAPPER = PLUGIN / "bin" / "plumb-contract-init"
PROJECT_BIN = PLUGIN / "bin" / "plumb-project"
ROOT = Path(tempfile.mkdtemp(prefix="plumb-contract-init-test-"))
FAILED: list[str] = []
_seq = [0]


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


def make_repo(branch: str = "main") -> Path:
    _seq[0] += 1
    repo = ROOT / f"repo-{_seq[0]}"
    repo.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", branch, str(repo)], check=True)
    return repo


def run(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([str(WRAPPER), *args], cwd=repo, capture_output=True, text=True, timeout=30)


@case("monorepo with TypeScript + Preact + check.sh: detects gates, boundaries, React rule and validates")
def _():
    repo = make_repo("main")
    (repo / "scripts").mkdir()
    check_sh = repo / "scripts" / "check.sh"
    check_sh.write_text("#!/usr/bin/env bash\n# supports --fast\necho ok\n", encoding="utf-8")
    check_sh.chmod(0o755)
    (repo / "scripts" / "static-check.mjs").write_text("console.log('ok')\n", encoding="utf-8")
    (repo / "scripts" / "diff-test.mjs").write_text("console.log('ok')\n", encoding="utf-8")
    (repo / "scripts" / "mutate.mjs").write_text("console.log('ok')\n", encoding="utf-8")
    (repo / "core" / "src").mkdir(parents=True)
    (repo / "core" / "package.json").write_text('{"name":"core","scripts":{"test":"node --test"}}\n', encoding="utf-8")
    (repo / "core" / "tsconfig.json").write_text("{}\n", encoding="utf-8")
    (repo / "web" / "src").mkdir(parents=True)
    (repo / "web" / "package.json").write_text(
        '{"name":"web","dependencies":{"preact":"^10.0.0"},"scripts":{"build":"vite build"}}\n',
        encoding="utf-8",
    )
    (repo / "web" / "tsconfig.json").write_text("{}\n", encoding="utf-8")

    done = run(repo, "--detect", "--json")
    assert done.returncode == 0, done.stderr
    payload = json.loads(done.stdout)
    det = payload["detected"]
    assert det["default_branch"] == "main", det
    assert det["uses_react"] is True, det
    assert det["gates"]["full"] == "./scripts/check.sh", det["gates"]
    assert det["gates"]["fast"] == "./scripts/check.sh --fast", det["gates"]
    assert det["gates"]["static"] == "node scripts/static-check.mjs", det["gates"]
    assert det["gates"]["diff"] == "node scripts/diff-test.mjs", det["gates"]
    assert det["gates"]["mutation"] == "node scripts/mutate.mjs", det["gates"]
    assert any(r["id"] == "core-no-outer-imports" and "web/**" in r["forbid"] for r in det["boundaries"]["rules"]), det["boundaries"]
    rule_ids = [r["id"] for r in det["code_policy"]["rules"]]
    assert "no-commented-code" in rule_ids and "no-comment-block" in rule_ids, rule_ids
    assert "no-type-suppression" in rule_ids and "no-new-effect" in rule_ids, rule_ids

    wrote = run(repo, "--write")
    assert wrote.returncode == 0 and "wrote: .plumb/project.toml" in wrote.stdout, (wrote.returncode, wrote.stdout, wrote.stderr)
    assert (repo / ".plumb" / "project.toml").is_file()
    exc = repo / ".plumb" / "code-policy-exceptions.tsv"
    assert exc.is_file() and exc.read_bytes() == b"", "exceptions file must be 0 bytes"
    assert "run/" in (repo / ".plumb" / ".gitignore").read_text(encoding="utf-8")

    validated = subprocess.run([str(PROJECT_BIN), "--json"], cwd=repo, capture_output=True, text=True, timeout=30)
    assert validated.returncode == 0, validated.stderr
    assert json.loads(validated.stdout)["outcome"] == "set", validated.stdout


@case("Python repository without React: detects pytest, Python suppressions, and omits no-new-effect")
def _():
    repo = make_repo("develop")
    (repo / "pyproject.toml").write_text("[project]\nname = 'demo'\n", encoding="utf-8")
    (repo / "src").mkdir()
    done = run(repo, "--detect", "--json")
    assert done.returncode == 0, done.stderr
    det = json.loads(done.stdout)["detected"]
    assert det["default_branch"] == "develop", det
    assert det["uses_react"] is False, det
    assert det["gates"]["fast"] == "pytest", det["gates"]
    assert det["gates"]["full"] == "pytest", det["gates"]
    assert "src/**/*.py" in det["code_policy"]["include"], det["code_policy"]
    rule_ids = [r["id"] for r in det["code_policy"]["rules"]]
    assert "no-new-effect" not in rule_ids, rule_ids
    sup = next(r for r in det["code_policy"]["rules"] if r["id"] == "no-type-suppression")
    assert "type:" in sup["pattern"] and "noqa" in sup["pattern"], sup


@case("Swift package: detects swift test, Sources glob, and swiftlint:disable")
def _():
    repo = make_repo("main")
    (repo / "Package.swift").write_text("// swift-tools-version: 5.9\n", encoding="utf-8")
    (repo / "Sources").mkdir()
    done = run(repo, "--detect", "--json")
    assert done.returncode == 0, done.stderr
    det = json.loads(done.stdout)["detected"]
    assert det["gates"]["fast"] == "swift test", det["gates"]
    assert "Sources/**/*.swift" in det["code_policy"]["include"], det["code_policy"]
    assert "**/Tests/**" in det["code_policy"]["exclude"], det["code_policy"]
    sup = next(r for r in det["code_policy"]["rules"] if r["id"] == "no-type-suppression")
    assert "swiftlint:disable" in sup["pattern"], sup


@case("--write refuses to overwrite an existing contract without --merge")
def _():
    repo = make_repo("main")
    (repo / ".plumb").mkdir()
    original = 'schema = 1\n\n[repo]\nbase_branch = "main"\n'
    (repo / ".plumb" / "project.toml").write_text(original, encoding="utf-8")
    done = run(repo, "--write")
    assert done.returncode == 2 and "--merge" in done.stderr, (done.returncode, done.stderr)
    assert (repo / ".plumb" / "project.toml").read_text(encoding="utf-8") == original


@case("--write --merge appends only missing deterministic tables and preserves existing keys")
def _():
    repo = make_repo("main")
    (repo / "package.json").write_text('{"scripts":{"test":"node --test","lint":"eslint ."}}\n', encoding="utf-8")
    (repo / ".plumb").mkdir()
    (repo / ".plumb" / "project.toml").write_text(
        'schema = 1\n\n[repo]\nbase_branch = "main"\n\n[gates]\nfast = "custom-fast"\n',
        encoding="utf-8",
    )
    done = run(repo, "--write", "--merge")
    assert done.returncode == 0, (done.returncode, done.stdout, done.stderr)
    assert "added boundaries, code_policy" in done.stdout, done.stdout
    validated = subprocess.run([str(PROJECT_BIN), "--json"], cwd=repo, capture_output=True, text=True, timeout=30)
    assert validated.returncode == 0, validated.stderr
    doc = json.loads(validated.stdout)["value"]
    assert doc["gates"] == {"fast": "custom-fast"}, doc["gates"]
    assert "boundaries" in doc and "code_policy" in doc, doc

    again = run(repo, "--write", "--merge")
    assert again.returncode == 0 and "up-to-date" in again.stdout, (again.returncode, again.stdout)


@case("--write --merge fails closed on an invalid existing contract")
def _():
    repo = make_repo("main")
    (repo / ".plumb").mkdir()
    (repo / ".plumb" / "project.toml").write_text("schema = 99\n", encoding="utf-8")
    done = run(repo, "--write", "--merge")
    assert done.returncode == 2 and "invalid" in done.stderr.lower(), (done.returncode, done.stderr)


@case("outside a git repository exits 2")
def _():
    non_git = ROOT / "plain-dir"
    non_git.mkdir()
    done = run(non_git, "--detect")
    assert done.returncode == 2 and "git repository" in done.stderr, (done.returncode, done.stderr)


shutil.rmtree(ROOT, ignore_errors=True)
if FAILED:
    print(f"\n{len(FAILED)} case(s) failed")
    sys.exit(1)
print("\nall cases ok")
