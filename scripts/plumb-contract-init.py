#!/usr/bin/env python3
"""Inspect a repository and draft, write, or extend its `.plumb/project.toml` contract.

    plumb-contract-init --detect [--json] [--worktree DIR]
    plumb-contract-init --write [--merge] [--worktree DIR]

Detects real repository facts (default branch, existing check scripts, package ecosystems,
monorepo boundaries, React/Preact usage) without fabricating commands that do not exist.
Validates the resulting contract through `scripts/plumb-project.py` before writing anything.

Exit codes:
  0  detected, written, merged, or already up-to-date
  2  usage error, outside a git repository, or existing contract refused without --merge
  3  Python 3.11+ (tomllib) is not available
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT_SCRIPT = HERE / "plumb-project.py"
REQUIRED_SECTIONS = ("gates", "boundaries", "code_policy")


def load_project():
    spec = importlib.util.spec_from_file_location("plumb_project_init", str(PROJECT_SCRIPT))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git_root(worktree: Path) -> Path | None:
    try:
        done = subprocess.run(
            ["git", "-C", str(worktree), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0 or not done.stdout.strip():
        return None
    return Path(done.stdout.strip())


def detect_default_branch(repo: Path) -> str:
    try:
        ref = subprocess.run(
            ["git", "-C", str(repo), "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD"],
            capture_output=True, text=True, timeout=5,
        )
        if ref.returncode == 0 and ref.stdout.strip().startswith("refs/remotes/origin/"):
            return ref.stdout.strip().removeprefix("refs/remotes/origin/")
    except (OSError, subprocess.SubprocessError):
        pass
    for candidate in ("main", "master", "develop"):
        try:
            chk = subprocess.run(
                ["git", "-C", str(repo), "show-ref", "--verify", "--quiet", f"refs/heads/{candidate}"],
                capture_output=True, timeout=5,
            )
            if chk.returncode == 0:
                return candidate
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        cur = subprocess.run(
            ["git", "-C", str(repo), "symbolic-ref", "--quiet", "--short", "HEAD"],
            capture_output=True, text=True, timeout=5,
        )
        name = cur.stdout.strip()
        if cur.returncode == 0 and name:
            return name
    except (OSError, subprocess.SubprocessError):
        pass
    return "main"


def read_json_safe(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def iter_package_dirs(repo: Path) -> list[Path]:
    """Return top-level repo plus shallow workspace/subpackage directories."""
    dirs = [repo]
    skip = {".git", ".plumb", "node_modules", "dist", "build", "target", ".build", ".next", "vendor", "__pycache__"}
    try:
        children = sorted(p for p in repo.iterdir() if p.is_dir() and p.name not in skip and not p.name.startswith("."))
    except OSError:
        return dirs
    for child in children:
        dirs.append(child)
        if child.name in ("packages", "apps", "services", "ios", "crates"):
            try:
                for grand in sorted(p for p in child.iterdir() if p.is_dir() and p.name not in skip and not p.name.startswith(".")):
                    dirs.append(grand)
            except OSError:
                pass
    return dirs


def detect_makefile_targets(repo: Path) -> set[str]:
    makefile = repo / "Makefile"
    if not makefile.is_file():
        return set()
    try:
        text = makefile.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return set()
    return set(re.findall(r"^([A-Za-z0-9_-]+)\s*:(?!=)", text, re.MULTILINE))


def detect_repo(repo: Path) -> dict:
    """Deterministically inspect `repo` and return structured detection results."""
    branch = detect_default_branch(repo)
    pkg_dirs = iter_package_dirs(repo)

    ecosystems: set[str] = set()
    uses_react = False
    node_packages: list[tuple[str, dict]] = []
    swift_packages: list[str] = []
    python_roots: list[str] = []
    go_roots: list[str] = []
    rust_roots: list[str] = []

    for d in pkg_dirs:
        rel = "" if d == repo else d.relative_to(repo).as_posix()
        pkg_json = d / "package.json"
        if pkg_json.is_file():
            data = read_json_safe(pkg_json) or {}
            node_packages.append((rel, data))
            ecosystems.add("ts" if (d / "tsconfig.json").is_file() else "js")
            deps = {}
            for section in ("dependencies", "devDependencies", "peerDependencies"):
                if isinstance(data.get(section), dict):
                    deps.update(data[section])
            if any(k in deps for k in ("react", "preact", "next")):
                uses_react = True
        if (d / "tsconfig.json").is_file():
            ecosystems.add("ts")
        if (d / "Package.swift").is_file():
            ecosystems.add("swift")
            swift_packages.append(rel)
        if (d / "pyproject.toml").is_file() or (d / "pytest.ini").is_file() or (d / "setup.py").is_file():
            ecosystems.add("python")
            python_roots.append(rel)
        if (d / "go.mod").is_file():
            ecosystems.add("go")
            go_roots.append(rel)
        if (d / "Cargo.toml").is_file():
            ecosystems.add("rust")
            rust_roots.append(rel)

    # Detect source include globs from real directories on disk.
    include_globs: list[str] = []
    seen_globs: set[str] = set()

    def add_glob(g: str) -> None:
        if g not in seen_globs:
            seen_globs.add(g)
            include_globs.append(g)

    ext_by_eco = {
        "ts": ("*.ts", "*.tsx"),
        "js": ("*.js", "*.jsx", "*.mjs"),
        "swift": ("*.swift",),
        "python": ("*.py",),
        "go": ("*.go",),
        "rust": ("*.rs",),
    }

    for rel, _ in node_packages:
        src_dir = (repo / rel / "src") if rel else (repo / "src")
        prefix = f"{rel}/src" if rel else "src"
        if src_dir.is_dir():
            exts = ext_by_eco["ts"] if "ts" in ecosystems else ext_by_eco["js"]
            for ext in exts:
                add_glob(f"{prefix}/**/{ext}")
    for rel in swift_packages:
        sources_dir = (repo / rel / "Sources") if rel else (repo / "Sources")
        prefix = f"{rel}/Sources" if rel else "Sources"
        if sources_dir.is_dir():
            add_glob(f"{prefix}/**/*.swift")
    for rel in python_roots:
        for candidate in ("src", "app", "lib"):
            d = (repo / rel / candidate) if rel else (repo / candidate)
            if d.is_dir():
                prefix = f"{rel}/{candidate}" if rel else candidate
                add_glob(f"{prefix}/**/*.py")
    for rel in go_roots:
        for candidate in ("cmd", "internal", "pkg"):
            d = (repo / rel / candidate) if rel else (repo / candidate)
            if d.is_dir():
                prefix = f"{rel}/{candidate}" if rel else candidate
                add_glob(f"{prefix}/**/*.go")
    for rel in rust_roots:
        src_dir = (repo / rel / "src") if rel else (repo / "src")
        prefix = f"{rel}/src" if rel else "src"
        if src_dir.is_dir():
            add_glob(f"{prefix}/**/*.rs")

    # Detect gates strictly from files and scripts that exist.
    gates: dict[str, str] = {}
    for check_rel in ("scripts/check.sh", "script/check.sh"):
        check_file = repo / check_rel
        if check_file.is_file():
            cmd = f"./{check_rel}" if os.access(check_file, os.X_OK) else f"bash {check_rel}"
            gates["full"] = cmd
            try:
                body = check_file.read_text(encoding="utf-8", errors="replace")
            except OSError:
                body = ""
            if "--fast" in body:
                gates["fast"] = f"{cmd} --fast"
            break

    if (repo / "scripts" / "static-check.mjs").is_file():
        gates["static"] = "node scripts/static-check.mjs"
    if (repo / "scripts" / "diff-test.mjs").is_file():
        gates["diff"] = "node scripts/diff-test.mjs"
    if (repo / "scripts" / "mutate.mjs").is_file():
        gates["mutation"] = "node scripts/mutate.mjs"

    root_pkg = next((data for rel, data in node_packages if rel == ""), None)
    root_scripts = root_pkg.get("scripts", {}) if isinstance(root_pkg, dict) and isinstance(root_pkg.get("scripts"), dict) else {}
    make_targets = detect_makefile_targets(repo)

    if "fast" not in gates:
        if "test:fast" in root_scripts:
            gates["fast"] = "npm run test:fast"
        elif "test" in root_scripts:
            gates["fast"] = "npm test"
        elif "test" in make_targets:
            gates["fast"] = "make test"
        elif "go" in ecosystems and "" in go_roots:
            gates["fast"] = "go test ./..."
        elif "rust" in ecosystems and "" in rust_roots:
            gates["fast"] = "cargo test"
        elif "swift" in ecosystems and "" in swift_packages:
            gates["fast"] = "swift test"
        elif "python" in ecosystems and "" in python_roots:
            gates["fast"] = "pytest"
        elif node_packages:
            test_cmds = [f"(cd {rel} && npm test)" for rel, data in node_packages
                         if rel and isinstance(data.get("scripts"), dict) and "test" in data["scripts"]]
            if test_cmds:
                gates["fast"] = " && ".join(test_cmds)

    if "static" not in gates:
        if "typecheck" in root_scripts:
            gates["static"] = "npm run typecheck"
        elif "lint" in root_scripts:
            gates["static"] = "npm run lint"
        elif "lint" in make_targets:
            gates["static"] = "make lint"

    if "full" not in gates:
        if "check" in root_scripts:
            gates["full"] = "npm run check"
        elif "check" in make_targets:
            gates["full"] = "make check"
        elif "fast" in gates and "static" in gates:
            gates["full"] = f"{gates['static']} && {gates['fast']}"
        elif "fast" in gates:
            gates["full"] = gates["fast"]

    # Detect obvious pure-core monorepo boundary rule if present.
    boundary_rules: list[dict] = []
    top_pkg_names = sorted({rel.split("/")[0] for rel, _ in node_packages if rel})
    if "core" in top_pkg_names and (repo / "core" / "src").is_dir():
        others = [p for p in top_pkg_names if p != "core"]
        if others:
            boundary_rules.append({
                "id": "core-no-outer-imports",
                "from": "core/src/**",
                "forbid": [f"{p}/**" for p in others],
                "hint": "Keep core/ pure; move runtime or UI adapters to the calling package.",
            })
    elif (repo / "packages" / "core" / "src").is_dir():
        pkg_siblings = sorted(
            p.name for p in (repo / "packages").iterdir()
            if p.is_dir() and p.name != "core" and not p.name.startswith(".")
        )
        forbid = [f"packages/{p}/**" for p in pkg_siblings]
        if (repo / "apps").is_dir():
            forbid.append("apps/**")
        if forbid:
            boundary_rules.append({
                "id": "core-no-outer-imports",
                "from": "packages/core/src/**",
                "forbid": forbid,
                "hint": "Keep packages/core pure; move adapter code to the calling app or package.",
            })

    # Build ecosystem-specific suppression regex.
    suppression_parts: list[str] = []
    if ecosystems & {"ts", "js"}:
        suppression_parts.extend([r"@ts-(ignore|nocheck)", r"eslint-disable", r"\bas\s+any\b"])
    if "swift" in ecosystems:
        suppression_parts.append(r"swiftlint:disable")
    if "python" in ecosystems:
        suppression_parts.extend([r"type:\s*ignore", r"#\s*noqa\b"])
    if "rust" in ecosystems:
        suppression_parts.append(r"#!?\[allow\(")
    if "go" in ecosystems:
        suppression_parts.append(r"//nolint\b")

    code_policy_rules: list[dict] = [
        {"id": "no-commented-code", "kind": "commented-code"},
        {"id": "no-comment-block", "kind": "comment-block", "min_lines": 4},
    ]
    if suppression_parts:
        code_policy_rules.append({
            "id": "no-type-suppression",
            "kind": "pattern",
            "pattern": "|".join(suppression_parts),
        })
    if uses_react:
        code_policy_rules.append({
            "id": "no-new-effect",
            "kind": "pattern",
            "pattern": r"\buse(Layout)?Effect\s*\(",
        })

    excludes = ["**/*.test.*", "**/*.spec.*", "**/generated/**", "**/.plumb/**"]
    if "swift" in ecosystems:
        excludes.append("**/Tests/**")

    return {
        "repo_root": str(repo),
        "default_branch": branch,
        "ecosystems": sorted(ecosystems),
        "uses_react": uses_react,
        "gates": gates,
        "boundaries": {
            "mode": "report",
            "rules": boundary_rules,
        },
        "code_policy": {
            "mode": "report",
            "include": include_globs,
            "exclude": excludes,
            "exceptions": ".plumb/code-policy-exceptions.tsv",
            "rules": code_policy_rules,
        },
    }


def toml_str(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def toml_list(values: list[str]) -> str:
    return "[" + ", ".join(toml_str(v) for v in values) + "]"


def render_repo_section(info: dict) -> str:
    branch = info["default_branch"]
    return "\n".join([
        "[repo]",
        f"base_branch = {toml_str(branch)}",
        f"production_branches = {toml_list([branch])}",
    ])


def render_gates_section(info: dict) -> str:
    lines = ["[gates]"]
    order = ("fast", "full", "static", "model", "diff", "mutation")
    for key in order:
        if key in info["gates"]:
            lines.append(f"{key} = {toml_str(info['gates'][key])}")
    return "\n".join(lines)


def render_boundaries_section(info: dict) -> str:
    lines = [
        "[boundaries]",
        f"mode = {toml_str(info['boundaries']['mode'])}",
    ]
    for rule in info["boundaries"]["rules"]:
        lines.extend([
            "",
            "[[boundaries.rule]]",
            f"id = {toml_str(rule['id'])}",
            f"from = {toml_str(rule['from'])}",
            f"forbid = {toml_list(rule['forbid'])}",
            f"hint = {toml_str(rule['hint'])}",
        ])
    return "\n".join(lines)


def render_code_policy_section(info: dict) -> str:
    cp = info["code_policy"]
    lines = [
        "[code_policy]",
        f"mode = {toml_str(cp['mode'])}",
    ]
    if cp["include"]:
        lines.append(f"include = {toml_list(cp['include'])}")
    if cp["exclude"]:
        lines.append(f"exclude = {toml_list(cp['exclude'])}")
    lines.append(f"exceptions = {toml_str(cp['exceptions'])}")
    for rule in cp["rules"]:
        lines.extend([
            "",
            "[[code_policy.rule]]",
            f"id = {toml_str(rule['id'])}",
            f"kind = {toml_str(rule['kind'])}",
        ])
        if "min_lines" in rule:
            lines.append(f"min_lines = {rule['min_lines']}")
        if "pattern" in rule:
            pat = rule["pattern"]
            if "'" not in pat:
                lines.append(f"pattern = '{pat}'")
            else:
                lines.append(f"pattern = {toml_str(pat)}")
    return "\n".join(lines)


def render_full_contract(info: dict) -> str:
    blocks = [
        "schema = 1",
        render_repo_section(info),
        render_gates_section(info),
        render_boundaries_section(info),
        render_code_policy_section(info),
    ]
    return "\n\n".join(blocks) + "\n"


def ensure_supporting_files(repo: Path) -> list[str]:
    created: list[str] = []
    plumb_dir = repo / ".plumb"
    plumb_dir.mkdir(parents=True, exist_ok=True)

    exc = plumb_dir / "code-policy-exceptions.tsv"
    if not exc.exists():
        exc.write_bytes(b"")
        created.append(".plumb/code-policy-exceptions.tsv")

    gitignore = plumb_dir / ".gitignore"
    if gitignore.exists():
        lines = gitignore.read_text(encoding="utf-8", errors="replace").splitlines()
        if not any(line.strip() in ("run/", "run") for line in lines):
            sep = "" if (not lines or gitignore.read_text(encoding="utf-8", errors="replace").endswith("\n")) else "\n"
            with gitignore.open("a", encoding="utf-8") as handle:
                handle.write(f"{sep}run/\n")
            created.append(".plumb/.gitignore (added run/)")
    else:
        gitignore.write_text("run/\n", encoding="utf-8")
        created.append(".plumb/.gitignore")

    return created


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="plumb-contract-init",
        description="Inspect a git repository and draft, write, or merge `.plumb/project.toml`.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--detect", action="store_true", help="inspect the repository and print a draft contract (default)")
    mode.add_argument("--write", action="store_true", help="write `.plumb/project.toml` and supporting files")
    parser.add_argument("--merge", action="store_true",
                        help="with --write, append only missing [gates]/[boundaries]/[code_policy] tables to an existing contract")
    parser.add_argument("--json", action="store_true", help="with --detect, print JSON with detected facts and draft TOML")
    parser.add_argument("--worktree", default=".", help="repository directory to inspect (default: current directory)")
    args = parser.parse_args(argv)

    if args.merge and not args.write:
        parser.error("--merge requires --write")
    if args.json and args.write:
        parser.error("--json is only supported with --detect")

    worktree = Path(args.worktree).resolve()
    if not worktree.is_dir():
        print(f"plumb-contract-init: not a directory: {args.worktree}", file=sys.stderr)
        return 2
    repo = git_root(worktree)
    if repo is None:
        print("plumb-contract-init: not inside a git repository", file=sys.stderr)
        return 2

    project = load_project()
    info = detect_repo(repo)
    draft = render_full_contract(info)

    if not args.write:
        if args.json:
            print(json.dumps({"detected": info, "toml": draft}, ensure_ascii=False, indent=2))
        else:
            sys.stdout.write(draft)
        return 0

    contract = repo / ".plumb" / "project.toml"
    section_renderers = {
        "gates": render_gates_section,
        "boundaries": render_boundaries_section,
        "code_policy": render_code_policy_section,
    }

    if contract.exists():
        if not args.merge:
            print(
                "plumb-contract-init: .plumb/project.toml already exists (pass --merge to append missing sections)",
                file=sys.stderr,
            )
            return 2
        existing_bytes = contract.read_bytes()
        outcome, doc, message, _ = project.evaluate(existing_bytes)
        if outcome == "unavailable":
            print(f"plumb-contract-init: unavailable: {message}", file=sys.stderr)
            return 3
        if outcome != "set" or not isinstance(doc, dict):
            print(f"plumb-contract-init: existing contract is invalid ({message}); fix it before merging", file=sys.stderr)
            return 2
        missing = [name for name in REQUIRED_SECTIONS if name not in doc]
        if not missing:
            support = ensure_supporting_files(repo)
            print("up-to-date: .plumb/project.toml already defines gates, boundaries, and code_policy")
            for item in support:
                print(f"created: {item}")
            return 0
        existing_text = existing_bytes.decode("utf-8")
        if not existing_text.endswith("\n"):
            existing_text += "\n"
        merged_text = existing_text + "\n" + "\n\n".join(section_renderers[m](info) for m in missing) + "\n"
        outcome, _, message, _ = project.evaluate(merged_text.encode("utf-8"))
        if outcome != "set":
            print(f"plumb-contract-init: generated contract failed validation ({message})", file=sys.stderr)
            return 2
        contract.write_text(merged_text, encoding="utf-8")
        support = ensure_supporting_files(repo)
        print(f"merged: .plumb/project.toml (added {', '.join(missing)})")
        for item in support:
            print(f"created: {item}")
        print("next: run `plumb-gates list`, `plumb-boundaries report`, and `plumb-code-policy report`")
        return 0

    outcome, _, message, _ = project.evaluate(draft.encode("utf-8"))
    if outcome == "unavailable":
        print(f"plumb-contract-init: unavailable: {message}", file=sys.stderr)
        return 3
    if outcome != "set":
        print(f"plumb-contract-init: generated contract failed validation ({message})", file=sys.stderr)
        return 2

    (repo / ".plumb").mkdir(parents=True, exist_ok=True)
    contract.write_text(draft, encoding="utf-8")
    support = ensure_supporting_files(repo)
    print("wrote: .plumb/project.toml")
    for item in support:
        print(f"created: {item}")
    print("next: review detected commands/rules, then run `plumb-gates list`, `plumb-boundaries report`, and `plumb-code-policy report`")
    return 0


if __name__ == "__main__":
    sys.exit(main())
