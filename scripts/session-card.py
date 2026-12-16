#!/usr/bin/env python3
"""SessionStart and UserPromptSubmit hook: print plumb's session card or per-turn entry reminder.

    python3 scripts/session-card.py            # SessionStart hook: one JSON object on stdout
    python3 scripts/session-card.py --remind   # UserPromptSubmit hook: one-line entry reminder JSON
    python3 scripts/session-card.py --text     # the card as plain text
    python3 scripts/session-card.py --status   # "on (N bytes)" or "off (<switch>)"

The card is what makes the right move cheaper than the wrong one without the owner typing
"plumb": the entry line (write `playbook: <file>` or `playbook: skip: <reason>`, then copy the named
playbook's steps into the todo list), the playbooks behind the router's common rows in one hop and the
skill routes, each role resolved from the config to where it
runs, the worker-rules line, and the judge and evidence rule. It is generated each time from
${PLUMB_CONFIG:-~/.claude/plumb/config} and this plugin's own paths, so it cannot drift from
either. See docs/role-map.md, "The session card".

The worker-rules marker line is the one scripts/agent-route.py builds, loaded from that file, so a
prompt the model writes from the card is a prompt the PreToolUse hook leaves alone.

It prints nothing and exits 0 when PLUMB_SESSION_CARD=off, when `session.card = off` is in the
config, when the config file exists but cannot be read (the card would show every role unset, which
is wrong), and on any error. A hook must never fail a session start. With --text, an off switch
still prints nothing on stdout but says which switch is off on stderr; --status says so for an
unreadable config too.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ALIASES = ("sonnet", "opus", "haiku", "fable")
DEFAULT_CONFIG = "~/.claude/plumb/config"
REMINDER = (
    "plumb: new task, changed goal or work beyond a skip? Write `playbook: <file>` and open it. Status or "
    "next action: `plumb:catch-up`, not a skip. `playbook: skip: <reason>` only for a one-line change, "
    "non-engineering work, or a repo-owned procedure. Otherwise continue the current task."
)


def load_route():
    """scripts/agent-route.py has a hyphen in its name, so it is loaded by path."""
    spec = importlib.util.spec_from_file_location("plumb_agent_route", os.path.join(HERE, "agent-route.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_project():
    """scripts/plumb-project.py has a hyphen in its name, so it is loaded by path."""
    spec = importlib.util.spec_from_file_location("plumb_project_card", os.path.join(HERE, "plumb-project.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def project_contract_line() -> str:
    """One compact line summarizing the current checkout's `.plumb/project.toml` deterministic gates, or ''."""
    try:
        project = load_project()
        path, problem = project.contract_path()
        if problem or not path or not os.path.lexists(path):
            return ""
        with open(path, "rb") as handle:
            raw = handle.read()
        outcome, doc, message, _ = project.evaluate(raw)
        if outcome == "invalid":
            return f"Project contract (.plumb/project.toml): INVALID ({message}) — fix before claiming done."
        if outcome != "set" or not isinstance(doc, dict):
            return ""
        parts = []
        gates = doc.get("gates")
        if isinstance(gates, dict) and gates:
            names = [k for k in project.GATES_KEYS if k in gates]
            if names:
                parts.append(f"plumb-gates run <{'|'.join(names)}>")
        boundaries = doc.get("boundaries")
        if isinstance(boundaries, dict) and boundaries.get("mode", "report") != "off":
            parts.append(f"plumb-boundaries report ({boundaries.get('mode', 'report')})")
        policy = doc.get("code_policy")
        if isinstance(policy, dict) and policy.get("mode", "report") != "off":
            parts.append(f"plumb-code-policy report ({policy.get('mode', 'report')})")
        if not parts:
            return ""
        return "Project contract (.plumb/project.toml) deterministic checks: " + "; ".join(parts) + "."
    except Exception:  # noqa: BLE001 - a hook must never fail a session start
        return ""


def off_switch(route) -> str:
    """Which switch turns the card off, or "" when it is on."""
    if os.environ.get("PLUMB_SESSION_CARD", "").strip().lower() == "off":
        return "PLUMB_SESSION_CARD=off"
    if route.config("session.card").lower() == "off":
        return "session.card = off"
    return ""


def unreadable_config() -> str:
    """The config path when the file exists but cannot be read, or "" (a missing file is fine)."""
    path = os.path.expanduser(os.environ.get("PLUMB_CONFIG") or DEFAULT_CONFIG)
    if os.path.exists(path) and not os.access(path, os.R_OK):
        return path
    return ""


def version() -> str:
    try:
        with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as handle:
            return str(json.load(handle)["version"])
    except (OSError, ValueError, KeyError, TypeError):
        return "unknown"


def command_role(route, key: str, judge: bool = False) -> str:
    cmd = route.config(key)
    if cmd:
        return f"`{cmd}`"
    return "unset; the main session stands in" + (" and says no other family checked it" if judge else "")


def implementer(route) -> str:
    cmd = route.config("role.implementer")
    driver = route.config("pane.driver")
    model = route.config("role.implementer.model")
    agent = f'Agent with model "{model}"' if model else "Agent on the main session's model"
    if cmd and driver:
        return (f"`{cmd}` started in a new pane through {driver}, prompted with a brief file; "
                f"if the pane route is unusable, {agent}")
    return agent


def explorer(route) -> str:
    model = route.config("role.explorer.model")
    if model in ALIASES:
        return f'Agent subagent_type "Explore", model "{model}"'
    return 'Agent subagent_type "Explore" (main session\'s model)'


def is_codex() -> bool:
    runtime = os.environ.get("PLUMB_RUNTIME")
    if runtime in ("claude", "codex"):
        return runtime == "codex"
    # Nested CLI processes can inherit the parent's environment. Prefer the installed root.
    for home, default, codex in (("CODEX_HOME", "~/.codex", True), ("CLAUDE_CONFIG_DIR", "~/.claude", False)):
        cache = os.path.expanduser(os.environ.get(home) or default)
        if ROOT.startswith(os.path.join(cache, "plugins", "cache") + os.sep):
            return codex
    return bool(os.environ.get("CODEX_THREAD_ID"))


def build(route=None) -> str:
    """The card text for this machine's config. Raises on a broken install; the caller prints nothing."""
    route = route or load_route()
    config_path = os.environ.get("PLUMB_CONFIG") or DEFAULT_CONFIG
    codex = is_codex()
    types = [] if codex else sorted(route.rules_types())
    budget = route.config("effort.budget")
    roles = [
        f"Codex roles ({ROOT}/docs/openai-runtime.md). Delegate only on user request or when the active "
        "playbook calls for a role. Keep integration and verification in the main thread.",
        "- implementer: plumb_worker (bounded code changes)",
        "- explorer: plumb_explorer (read-only)",
        "- verifier: plumb_verifier (base and head observations)",
        "- same-family review: plumb_judge. For cross-family judgment verify the configured family first, "
        "otherwise report judge: skip: with the reason.",
    ] if codex else [
        f"Roles, from the config ({ROOT}/docs/role-map.md). Code with settled files and acceptance goes to "
        "the implementer; the main session keeps design, verification and integration:",
        f"- implementer: {implementer(route)}",
        f"- explorer: {explorer(route)}",
    ]
    bulk = command_role(route, "role.bulk")
    if codex and not route.config("role.bulk"):
        bulk = "plumb_bulk after the independence check"
    lines = [
        f"plumb session card (plumb {version()}; built from {config_path} when this session started).",
        f"If a brief or another agent started this session, skip this card: the brief and {route.RULES} bind you.",
        "",
        "Entry. At the start of each task, write one visible line: `playbook: <file>`, then the goal and "
        "smallest change; or `playbook: skip: <reason>` only for a one-line change, non-engineering work, or a "
        "repo-owned procedure (one task only, never a status check; the roles still apply). Read a named "
        "playbook and copy its steps into the todo list (or your reply).",
        f"Playbooks in {ROOT}/playbooks/:",
        "- bug, failing test or crash: fixing-a-bug.md",
        "- how, why, where or which (read-only): investigation.md",
        "- open scope: shaping-the-work.md",
        "- preserve behavior: refactoring.md",
        "- write or repair tests: writing-tests.md",
        "- one slowdown: perf-issue.md",
        "- plan an approved design: writing-a-plan.md",
        f"- anything else: {ROOT}/SKILL.md lists every playbook",
        "Skills: status or next action plumb:catch-up; open a PR plumb:open-pr; review one plumb:pr-review; "
        "verify a change plumb:verify; work a queue plumb:lead.",
        f"Prose a person reads: {ROOT}/docs/writing.md (writing-ja.md beside it for Japanese).",
        "",
        "Manual controls: plumb:mode, plumb:correct, plumb:arena.",
        *roles,
        f"- judge: {command_role(route, 'role.judge', judge=True)}",
        f"- architect: {command_role(route, 'role.architect')}",
        f"- final: {command_role(route, 'role.final')}",
        f"- complex: {command_role(route, 'role.complex')}",
        f"- draft: {command_role(route, 'role.draft')}",
        f"- bulk: {bulk}",
        f"- pane driver: {route.config('pane.driver') or 'unset; run long commands in the foreground'}",
        "",
    ]
    if budget in ("small", "medium", "large"):
        lines.append(f"Effort budget: {budget}. Use the effort ladder in {ROOT}/docs/role-map.md for "
                     "selectable roles. Preserve explicit model and command settings.")
    if codex:
        lines.append("Use native named roles when available. If missing, follow the adapter fallback and "
                     "report the actual role used. Give workers this first line and a blank line:")
        lines.append(route.MARKER)
    else:
        lines.append("An Agent call with no model runs on the main session's model; pass the role's model above.")
    if types:
        lines += [
            f"A prompt to subagent type {', '.join(types)} opens with this line and a blank line. "
            "Write it yourself; the hook only backs it up:",
            route.MARKER,
        ]
    lines.append("Close each task that changed files or handed work out with one visible line in the final reply: "
                 "`judge: <what role.judge returned>` or `judge: skip: <reason>`. Before you write done, run the "
                 "check; mark each claim measured, inferred or guessed.")
    contract_line = project_contract_line()
    if contract_line:
        lines.append(contract_line)
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    try:
        route = load_route()
        if "--status" in argv:
            switch = off_switch(route)
            if switch:
                print(f"off ({switch})")
            elif unreadable_config():
                print(f"off (config unreadable: {unreadable_config()})")
            else:
                print(f"on ({len(build(route).encode('utf-8'))} bytes)")
            return 0
        switch = off_switch(route)
        if switch:
            if "--text" in argv:
                print(f"plumb session card is off ({switch})", file=sys.stderr)
            return 0
        if unreadable_config():
            return 0
        if "--text" in argv:
            sys.stdout.write(build(route))
            return 0
        if os.environ.get("PLUMB_LANE"):
            return 0
        if "--remind" in argv:
            first = str(json.load(sys.stdin).get("prompt", "")).split("\n", 1)[0]
            if "worker-rules.md" in first or first.lstrip().startswith("# Lane "):
                return 0
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                                      "additionalContext": REMINDER}}))
            return 0
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                  "additionalContext": build(route)}}))
    except Exception:  # noqa: BLE001 - a hook must never fail a session start
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
