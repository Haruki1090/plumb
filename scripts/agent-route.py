#!/usr/bin/env python3
"""PreToolUse hook for the Agent tool: three behaviours, the second and third of them opt-in.

Claude Code runs a built-in Explore subagent on the main session's model, and the
CLAUDE_CODE_SUBAGENT_MODEL environment variable does not change it. A PreToolUse hook can: it
answers with `updatedInput`, the whole tool input plus whatever it changes, and Claude Code runs
the call with that. See docs/role-map.md.

Reads the hook JSON on stdin and prints nothing and exits 0 (the call goes ahead as it was) unless
one of these applies. 3 is evaluated first; when it applies the call is refused and 1 and 2 are not
applied. 1 and 2 can both apply to one call; then one `updatedInput` carries both.

1. Explorer model (on by default, only when role.explorer.model is set). All of these hold:
   - tool_input.subagent_type is "Explore"
   - tool_input has no model (a model the caller chose wins)
   - role.explorer.model (scripts/plumb-config.sh, which honours PLUMB_CONFIG) is an alias the
     Agent tool accepts: sonnet, opus, haiku or fable
   Then `model` is added.

2. Worker rules (off unless worker.rules.types is set). All of these hold:
   - worker.rules.types (scripts/plumb-config.sh) is a comma-separated list of subagent type
     names, and tool_input.subagent_type equals one of them exactly (names are trimmed; an unset
     or empty key means the feature is off and no call is touched)
   - tool_input.prompt is a string that does not already start with the marker line
   - docs/worker-rules.md exists in the plugin root this script sits in
   Then `prompt` becomes the marker line, a blank line, and the original prompt. The marker line
   is `Read <absolute path to docs/worker-rules.md> first; it binds this task.` Running it again
   on the result changes nothing. A rule the delegate must follow cannot depend on the coordinator
   remembering to paste it, which is why this is a hook (docs/role-map.md).

3. Pane route (off unless pane.route.types and pane.session.env are set). All of these hold:
   - tool_input.subagent_type is a string listed in pane.route.types (read like worker.rules.types)
   - tool_input.prompt is a string
   - pane.driver and role.implementer are both non-empty
   - pane.session.env names an environment variable, and it is non-empty in this hook's environment
   - the environment variable PLUMB_LANE is unset or empty (a lane's own subagents stay as they are)
   - no line of the prompt starts (leading spaces or tabs allowed) with `pane: skip: ` and a reason.
     Lines are looked at only when everything above holds, and in time linear in the prompt
   Then the call is refused: `permissionDecision` is "deny", and the reason says how to start the
   work as a lane (pane.launch and pane.wait are quoted verbatim) and how to skip visibly.

Only 3 writes a permissionDecision, and only "deny": 1 and 2 change the input, not whether the
call is allowed. Any exception means "print nothing, exit 0".
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

ALIASES = ("sonnet", "opus", "haiku", "fable")
HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(os.path.dirname(HERE), "docs", "worker-rules.md")
MARKER = f"Read {RULES} first; it binds this task."
PANE_SKIP = "pane: skip: "


def config(key: str) -> str:
    try:
        out = subprocess.run(["bash", os.path.join(HERE, "plumb-config.sh"), key, ""],
                             capture_output=True, text=True, timeout=5, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return ""
    return out.stdout.strip() if out.returncode == 0 else ""


def explorer_model() -> str:
    return config("role.explorer.model")


def type_names(key: str) -> set[str]:
    return {name.strip() for name in config(key).split(",") if name.strip()}


def rules_types() -> set[str]:
    return type_names("worker.rules.types")


def has_skip_line(prompt: str) -> bool:
    """Whether a line, after its leading spaces and tabs, is PANE_SKIP followed by a reason."""
    for line in prompt.split("\n"):
        line = line.lstrip(" \t")
        if line.startswith(PANE_SKIP):
            reason = line[len(PANE_SKIP):]
            if reason and not reason[0].isspace():
                return True
    return False


def pane_refusal(kind, prompt) -> str:
    """Why this call is refused in favour of a pane lane (behaviour 3), or "" when it is not."""
    # What needs no config read comes first.
    if not (isinstance(kind, str) and isinstance(prompt, str)):
        return ""
    if os.environ.get("PLUMB_LANE"):
        return ""
    if kind not in type_names("pane.route.types"):
        return ""
    session_env = config("pane.session.env")
    if not session_env or not os.environ.get(session_env):
        return ""
    driver = config("pane.driver")
    implementer = config("role.implementer")
    if not (driver and implementer) or has_skip_line(prompt):
        return ""
    launch = config("pane.launch")
    wait = config("pane.wait")
    sentences = [
        f"plumb: this session can drive panes (pane.driver = {driver}, ${session_env} is set), "
        f"so {kind} work starts as a visible lane, not a subagent.",
        f"Write the brief to a file and start role.implementer in the task's worktree: {launch}" if launch
        else f"Write the brief to a file and start role.implementer ({implementer}) in the task's worktree "
             "through the pane driver, following its installed instructions.",
        f"Wait: {wait}" if wait else "",
        "Independent pieces get one lane each, in separate worktrees, started in the same reply.",
        "If a subagent is right here (the owner asked for one, or the work is short and read-only), send the "
        "call again with a line `pane: skip: <reason>` in the prompt and say the skip in your reply.",
    ]
    return " ".join(sentence for sentence in sentences if sentence)


def main() -> int:
    try:
        data = json.load(sys.stdin)
        tool_input = data["tool_input"]
        if not isinstance(tool_input, dict):
            return 0
        updated = dict(tool_input)
        kind = tool_input.get("subagent_type")
        prompt = tool_input.get("prompt")
        refusal = pane_refusal(kind, prompt)
        if refusal:
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": refusal,
            }}))
            return 0
        if kind == "Explore" and "model" not in tool_input:
            model = explorer_model()
            if model in ALIASES:
                updated["model"] = model
        if (isinstance(kind, str) and isinstance(prompt, str) and not (prompt == MARKER or prompt.startswith(MARKER + "\n"))
                and os.path.isfile(RULES) and kind in rules_types()):
            updated["prompt"] = f"{MARKER}\n\n{prompt}"
        if updated == tool_input:
            return 0
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "updatedInput": updated,
        }}))
    except Exception:  # noqa: BLE001 - a hook must never fail an Agent call
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
