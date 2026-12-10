#!/usr/bin/env python3
"""Check declarative architecture, import, and leak boundaries from `.plumb/project.toml` `[boundaries]`.

    plumb-boundaries report [--worktree DIR] [--json]

Standard library only (Python 3.11+ with tomllib). Scans tracked and untracked (non-ignored)
regular files in the target worktree against `[boundaries]` rules from the current checkout's
`.plumb/project.toml`.
"""
from __future__ import annotations

import importlib.util
import json
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

USAGE = """usage: plumb-boundaries report [--worktree DIR] [--json]

Checks import and pattern boundaries defined in `.plumb/project.toml` (`[boundaries]`).

Exit status:
  0  clean, skipped (no contract / no [boundaries] / mode = "off"), or mode = "report"
  1  findings with mode = "enforce"
  2  invalid contract, git failure, or usage error
  3  Python 3.11+ (tomllib) is unavailable
"""

JS_EXTS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"}
PY_EXTS = {".py"}
SWIFT_EXTS = {".swift"}
GO_EXTS = {".go"}
RUST_EXTS = {".rs"}

JS_IMPORT_RES = (
    re.compile(r"""(?:^|[\s;])(?:import|export)\s+(?:type\s+)?(?:[^'"`]*?\s+from\s+)?['"]([^'"]+)['"]"""),
    re.compile(r"""\b(?:import|require)\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
)
SWIFT_IMPORT_RE = re.compile(r"""^\s*(?:@\w+\s+)*(?:public\s+|internal\s+|private\s+|fileprivate\s+)?import\s+(?:typealias|struct|class|enum|protocol|let|var|func\s+)?([A-Za-z_][A-Za-z0-9_.]*)""")
PY_IMPORT_RE = re.compile(r"""^\s*(?:from\s+([A-Za-z0-9_.]+)\s+import|import\s+([A-Za-z0-9_.]+))""")
GO_IMPORT_RE = re.compile(r"""^\s*(?:import\s+)?(?:[A-Za-z0-9_.]+\s+)?"([^"]+)"\s*$""")
RUST_USE_RE = re.compile(r"""^\s*(?:pub\s+)?(?:use|extern\s+crate)\s+([A-Za-z0-9_:]+)""")


def load_project():
    spec = importlib.util.spec_from_file_location("plumb_project_mod", HERE / "plumb-project.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def glob_to_regex(pattern: str) -> re.Pattern:
    """Convert a repo-relative glob supporting *, ?, [...], and ** across directory boundaries."""
    parts = []
    i = 0
    n = len(pattern)
    while i < n:
        ch = pattern[i]
        if ch == "*":
            if i + 1 < n and pattern[i + 1] == "*":
                if i + 2 < n and pattern[i + 2] == "/":
                    parts.append("(?:.*/)?")
                    i += 3
                else:
                    parts.append(".*")
                    i += 2
            else:
                parts.append("[^/]*")
                i += 1
        elif ch == "?":
            parts.append("[^/]")
            i += 1
        elif ch == "[":
            end = pattern.find("]", i + 1)
            if end == -1:
                parts.append(re.escape(ch))
                i += 1
            else:
                cls = pattern[i + 1:end]
                if cls.startswith("!"):
                    cls = "^" + cls[1:]
                parts.append("[" + cls + "]")
                i = end + 1
        else:
            parts.append(re.escape(ch))
            i += 1
    return re.compile("^" + "".join(parts) + "$")


def match_any(path: str, compiled: list[re.Pattern]) -> bool:
    return any(rx.match(path) is not None for rx in compiled)


def list_repo_files(worktree: str) -> list[str]:
    done = subprocess.run(
        ["git", "-C", worktree, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        capture_output=True,
    )
    if done.returncode != 0:
        raise RuntimeError(done.stderr.decode("utf-8", errors="replace").strip() or "git ls-files failed")
    raw = done.stdout.split(b"\0")
    out = []
    for entry in raw:
        if not entry:
            continue
        rel = os.fsdecode(entry)
        full = os.path.join(worktree, rel)
        if os.path.isfile(full) and not os.path.islink(full):
            out.append(rel)
    return sorted(set(out))


def extract_imports(rel: str, text: str) -> list[tuple[int, str, str]]:
    """Return list of (line_no, raw_specifier, resolved_repo_path_or_specifier)."""
    ext = Path(rel).suffix.lower()
    out: list[tuple[int, str, str]] = []
    parent = posixpath.dirname(rel)

    if ext in JS_EXTS:
        in_block = False
        for lineno, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if in_block:
                if "*/" in stripped:
                    in_block = False
                continue
            if stripped.startswith("//"):
                continue
            if stripped.startswith("/*"):
                if "*/" not in stripped[2:]:
                    in_block = True
                continue
            for rx in JS_IMPORT_RES:
                for m in rx.finditer(line):
                    spec = m.group(1)
                    resolved = posixpath.normpath(posixpath.join(parent, spec)) if spec.startswith(".") else spec
                    out.append((lineno, spec, resolved))
    elif ext in SWIFT_EXTS:
        for lineno, line in enumerate(text.splitlines(), 1):
            m = SWIFT_IMPORT_RE.match(line)
            if m:
                spec = m.group(1)
                out.append((lineno, spec, spec))
    elif ext in PY_EXTS:
        for lineno, line in enumerate(text.splitlines(), 1):
            m = PY_IMPORT_RE.match(line)
            if m:
                spec = m.group(1) or m.group(2)
                out.append((lineno, spec, spec))
    elif ext in GO_EXTS:
        for lineno, line in enumerate(text.splitlines(), 1):
            m = GO_IMPORT_RE.match(line)
            if m:
                spec = m.group(1)
                out.append((lineno, spec, spec))
    elif ext in RUST_EXTS:
        for lineno, line in enumerate(text.splitlines(), 1):
            m = RUST_USE_RE.match(line)
            if m:
                spec = m.group(1)
                out.append((lineno, spec, spec))
    return out


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        sys.stdout.write(USAGE)
        return 0
    if argv[0] != "report":
        print(f"plumb-boundaries: usage: unknown subcommand {argv[0]!r} (see --help)", file=sys.stderr)
        return 2

    as_json = False
    worktree: str | None = None
    i = 1
    while i < len(argv):
        arg = argv[i]
        if arg in ("-h", "--help"):
            sys.stdout.write(USAGE)
            return 0
        elif arg == "--json":
            as_json = True
        elif arg == "--worktree":
            if i + 1 >= len(argv):
                print("plumb-boundaries: usage: --worktree requires a directory", file=sys.stderr)
                return 2
            worktree = argv[i + 1]
            i += 1
        else:
            print(f"plumb-boundaries: usage: unknown option {arg} (see --help)", file=sys.stderr)
            return 2
        i += 1

    project = load_project()
    try:
        import tomllib  # noqa: F401
    except ImportError:
        print(f"plumb-boundaries: unavailable: {project.UNAVAILABLE_MESSAGE}", file=sys.stderr)
        return 3

    path, problem = project.contract_path()
    if problem:
        print(f"plumb-boundaries: invalid: {project.FILE_LABEL}: {problem}", file=sys.stderr)
        return 2
    if not os.path.lexists(path):
        if as_json:
            print(json.dumps({"schema": 1, "outcome": "skip", "findings": [], "counts": {}}))
        else:
            print("skip: no boundaries")
        return 0

    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except OSError:
        print(f"plumb-boundaries: invalid: {project.FILE_LABEL}: cannot read the file", file=sys.stderr)
        return 2

    outcome, doc, message, warnings = project.evaluate(raw)
    if outcome == "unavailable":
        print(f"plumb-boundaries: unavailable: {message}", file=sys.stderr)
        return 3
    if outcome == "invalid":
        print(f"plumb-boundaries: invalid: {message}", file=sys.stderr)
        return 2
    for warn in warnings:
        print(f"plumb-boundaries: warning: unknown key {warn}", file=sys.stderr)

    boundaries = doc.get("boundaries")
    if not boundaries:
        if as_json:
            print(json.dumps({"schema": 1, "outcome": "skip", "findings": [], "counts": {}}))
        else:
            print("skip: no boundaries")
        return 0

    mode = boundaries.get("mode", "report")
    if mode == "off":
        if as_json:
            print(json.dumps({"schema": 1, "outcome": "skip", "findings": [], "counts": {}}))
        else:
            print("skip: boundaries off")
        return 0

    if worktree is None:
        done = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        if done.returncode != 0 or not done.stdout.strip():
            print("plumb-boundaries: invalid: cannot locate repository root", file=sys.stderr)
            return 2
        worktree = done.stdout.strip()

    try:
        files = list_repo_files(worktree)
    except RuntimeError as error:
        print(f"plumb-boundaries: error: {error}", file=sys.stderr)
        return 2

    rules = boundaries.get("rule", [])
    compiled_rules = []
    counts: dict[str, int] = {}
    for rule in rules:
        rid = rule["id"]
        counts[rid] = 0
        from_pats = [rule["from"]] if isinstance(rule["from"], str) else list(rule["from"])
        compiled_rules.append({
            "id": rid,
            "from": [glob_to_regex(p) for p in from_pats],
            "exclude": [glob_to_regex(p) for p in rule.get("exclude", [])],
            "forbid": [glob_to_regex(p) for p in rule.get("forbid", [])],
            "forbid_patterns": [re.compile(p) for p in rule.get("forbid_patterns", [])],
            "hint": rule.get("hint", ""),
        })

    findings = []
    scanned = 0
    for rel in files:
        active = [r for r in compiled_rules if match_any(rel, r["from"]) and not match_any(rel, r["exclude"])]
        if not active:
            continue
        scanned += 1
        full = os.path.join(worktree, rel)
        try:
            text = Path(full).read_text(encoding="utf-8", errors="replace")
        except OSError as error:
            print(f"plumb-boundaries: error: cannot read {rel}: {error}", file=sys.stderr)
            return 2

        imports = extract_imports(rel, text) if any(r["forbid"] for r in active) else []
        lines = text.splitlines() if any(r["forbid_patterns"] for r in active) else []

        for rule in active:
            rid = rule["id"]
            if rule["forbid"]:
                for lineno, raw_spec, resolved in imports:
                    if match_any(raw_spec, rule["forbid"]) or match_any(resolved, rule["forbid"]):
                        excerpt = f"import {raw_spec}"[:80]
                        entry = {"rule": rid, "path": rel, "line": lineno, "excerpt": excerpt}
                        if rule["hint"]:
                            entry["hint"] = rule["hint"]
                        findings.append(entry)
                        counts[rid] += 1
            if rule["forbid_patterns"]:
                in_block = False
                for lineno, line in enumerate(lines, 1):
                    stripped = line.strip()
                    if in_block:
                        if "*/" in stripped:
                            in_block = False
                        continue
                    if stripped.startswith("//") or stripped.startswith("#"):
                        continue
                    if stripped.startswith("/*"):
                        if "*/" not in stripped[2:]:
                            in_block = True
                        continue
                    for pat in rule["forbid_patterns"]:
                        if pat.search(line):
                            entry = {"rule": rid, "path": rel, "line": lineno, "excerpt": stripped[:80]}
                            if rule["hint"]:
                                entry["hint"] = rule["hint"]
                            findings.append(entry)
                            counts[rid] += 1
                            break

    result_outcome = "findings" if findings else "clean"
    if as_json:
        print(json.dumps({
            "schema": 1,
            "outcome": result_outcome,
            "mode": mode,
            "scanned": scanned,
            "findings": findings,
            "counts": counts,
        }))
    else:
        for f in findings:
            suffix = f"\thint: {f['hint']}" if f.get("hint") else ""
            print(f"{f['rule']}\t{f['path']}:{f['line']}\t{f['excerpt']}{suffix}")
        if not findings:
            print(f"clean (scanned {scanned} files)")
        for rid, count in counts.items():
            print(f"summary: {rid} {count}")

    return 1 if (findings and mode == "enforce") else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
