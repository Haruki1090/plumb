#!/usr/bin/env python3
"""SessionStart and PreToolUse (Edit|Write) hook: guard the repository's `.plumb/project.toml`.

    python3 scripts/contract-guard.py             # SessionStart hook: notify when contract is absent/incomplete/invalid
    python3 scripts/contract-guard.py --pre-edit  # PreToolUse hook (Edit|Write): advise or block edits until contract exists
    python3 scripts/contract-guard.py --status    # print active mode and source

Controlled by `PLUMB_CONTRACT_GUARD` or `contract.guard` in ${PLUMB_CONFIG:-~/.claude/plumb/config}:

    advise (default)  SessionStart surfaces missing/incomplete/invalid contract with `plumb-contract-init`
                      commands; PreToolUse emits non-blocking additionalContext when absent or invalid.
    strict            Same SessionStart behavior, plus PreToolUse denies Edit|Write to non-`.plumb/`
                      files while `.plumb/project.toml` is absent or invalid. Edits under `.plumb/` are
                      always allowed so the agent can create or repair the contract on the spot.
    off               Silent, exit 0.

Silent when `PLUMB_LANE` is set, outside a git repository, or when Python < 3.11 lacks `tomllib`.
Any exception means "print nothing, exit 0" so a hook never breaks a session or tool call.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODES = ("off", "advise", "strict")
REQUIRED_SECTIONS = ("gates", "boundaries", "code_policy")


def load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, str(HERE / filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def guard_mode(route) -> tuple[str, str]:
    """Return (mode, source) where mode is one of off|advise|strict."""
    env_val = os.environ.get("PLUMB_CONTRACT_GUARD", "").strip().lower()
    if env_val in MODES:
        return env_val, "PLUMB_CONTRACT_GUARD"
    cfg_val = route.config("contract.guard").strip().lower()
    if cfg_val in MODES:
        return cfg_val, "contract.guard"
    return "advise", "default"


def nearest_existing_dir(path: Path) -> Path | None:
    current = path if path.is_dir() else path.parent
    while True:
        if current.is_dir():
            return current
        parent = current.parent
        if parent == current:
            return None
        current = parent


def git_root(start_dir: Path) -> Path | None:
    try:
        done = subprocess.run(
            ["git", "-C", str(start_dir), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=5, stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0 or not done.stdout.strip():
        return None
    return Path(done.stdout.strip()).resolve()


def is_under_plumb_dir(target: Path, repo_root: Path) -> bool:
    try:
        rel = target.resolve(strict=False).relative_to(repo_root.resolve(strict=False))
    except ValueError:
        return False
    return bool(rel.parts) and rel.parts[0] == ".plumb"


def inspect_contract(project, repo_root: Path) -> tuple[str, str, list[str]]:
    """Return (status, message, missing_sections).

    status is one of: absent | invalid | unavailable | incomplete | complete
    """
    contract = repo_root / ".plumb" / "project.toml"
    if not os.path.lexists(contract):
        return "absent", "no contract file", list(REQUIRED_SECTIONS)
    try:
        raw = contract.read_bytes()
    except OSError:
        return "invalid", ".plumb/project.toml: cannot read the file", []
    outcome, doc, message, _ = project.evaluate(raw)
    if outcome == "unavailable":
        return "unavailable", message, []
    if outcome != "set" or not isinstance(doc, dict):
        return "invalid", message or "invalid contract", []
    missing = [key for key in REQUIRED_SECTIONS if key not in doc]
    if missing:
        return "incomplete", "", missing
    return "complete", "", []


def handle_session_start(project) -> int:
    repo = git_root(Path.cwd())
    if repo is None:
        return 0
    status, message, missing = inspect_contract(project, repo)
    if status in ("complete", "unavailable"):
        return 0
    if status == "absent":
        context = (
            "plumb contract guard: this repository has no `.plumb/project.toml` yet. "
            "Before non-trivial changes, run `plumb-contract-init --detect` (then `plumb-contract-init --write` "
            f"to create it) and tailor `[gates]`, `[boundaries]`, and `[code_policy]` per "
            f"{ROOT}/playbooks/hardening-a-repo.md."
        )
    elif status == "invalid":
        context = (
            f"plumb contract guard: `.plumb/project.toml` is INVALID ({message}). "
            "Fix `.plumb/project.toml` before making changes so deterministic gates and policies apply."
        )
    else:
        context = (
            f"plumb contract guard: `.plumb/project.toml` is missing deterministic sections: {', '.join(missing)}. "
            "Run `plumb-contract-init --write --merge` to append starter tables without changing existing keys."
        )
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": context,
        }
    }))
    return 0


def handle_pre_edit(project, mode: str) -> int:
    data = json.load(sys.stdin)
    tool_input = data.get("tool_input")
    if not isinstance(tool_input, dict):
        return 0
    raw_path = tool_input.get("file_path")
    if not isinstance(raw_path, str) or not raw_path.strip():
        return 0
    target = Path(raw_path)
    if not target.is_absolute():
        target = Path.cwd() / target
    probe_dir = nearest_existing_dir(target)
    if probe_dir is None:
        return 0
    repo = git_root(probe_dir)
    if repo is None:
        return 0
    if is_under_plumb_dir(target, repo):
        return 0

    status, message, _ = inspect_contract(project, repo)
    if status not in ("absent", "invalid"):
        return 0

    if mode == "strict":
        if status == "absent":
            reason = (
                "plumb contract guard (strict): `.plumb/project.toml` is missing in this repository. "
                "Create it first by running `plumb-contract-init --write` (or writing `.plumb/project.toml` "
                "directly; edits under `.plumb/` are always allowed), verify with `plumb-gates list`, "
                "`plumb-boundaries report`, and `plumb-code-policy report`, then retry this edit."
            )
        else:
            reason = (
                f"plumb contract guard (strict): `.plumb/project.toml` is INVALID ({message}). "
                "Fix `.plumb/project.toml` first (edits under `.plumb/` are always allowed) before editing product files."
            )
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }))
        return 0

    if status == "absent":
        context = (
            "plumb contract guard: `.plumb/project.toml` is missing in this repository. "
            "Run `plumb-contract-init --write` to create starter `[gates]`, `[boundaries]`, and `[code_policy]` "
            "on the spot (set `contract.guard = strict` to block edits until it exists)."
        )
    else:
        context = (
            f"plumb contract guard: `.plumb/project.toml` is INVALID ({message}). "
            "Fix `.plumb/project.toml` so deterministic checks apply."
        )
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "additionalContext": context,
        }
    }))
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        route = load_module("plumb_agent_route_guard", "agent-route.py")
        mode, source = guard_mode(route)
        if "--status" in argv:
            print(f"{mode} ({source})")
            return 0
        if mode == "off" or os.environ.get("PLUMB_LANE"):
            return 0
        project = load_module("plumb_project_guard", "plumb-project.py")
        if "--pre-edit" in argv:
            return handle_pre_edit(project, mode)
        return handle_session_start(project)
    except Exception:  # noqa: BLE001 - a hook must never fail a session start or tool call
        return 0


if __name__ == "__main__":
    sys.exit(main())
