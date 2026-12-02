#!/usr/bin/env python3
"""Regression suite for the Agent PreToolUse hook (scripts/agent-route.py).

    python3 -B scripts/test-agent-route.py

One `ok` / `NG` line per case; exit 1 when any case is NG. The hook gets its JSON on stdin and
reads role.explorer.model, worker.rules.types and the pane route keys from a throwaway config
(PLUMB_CONFIG). PLUMB_LANE and the suite's own marker variable are not inherited from the caller; a
case that needs one sets it. No network and no `claude`.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOOK = HERE / "agent-route.py"
ROOT = Path(tempfile.mkdtemp(prefix="plumb-agent-route-test-"))
FAILED: list[str] = []
SESSION_ENV = "PLUMB_TEST_PANE_SESSION"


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


def config(text: str | None) -> Path:
    """A config file holding `text` (None: a path that does not exist)."""
    path = ROOT / f"config-{len(list(ROOT.iterdir()))}"
    if text is not None:
        path.write_text(text)
    return path


def run(stdin: str, cfg: Path, hook: Path = HOOK, extra: dict[str, str] | None = None,
        timeout: float = 30) -> tuple[int, str]:
    env = {key: value for key, value in os.environ.items() if key not in ("PLUMB_LANE", SESSION_ENV)}
    env.update({"PLUMB_CONFIG": str(cfg), **(extra or {})})
    out = subprocess.run([sys.executable, str(hook)], input=stdin, capture_output=True, text=True, env=env,
                         timeout=timeout)
    return out.returncode, out.stdout


def call(tool_input, cfg: Path, hook: Path = HOOK, extra: dict[str, str] | None = None,
         timeout: float = 30) -> tuple[int, str]:
    event = {"hook_event_name": "PreToolUse", "tool_name": "Agent"}
    if tool_input is not None:
        event["tool_input"] = tool_input
    return run(json.dumps(event), cfg, hook, extra, timeout)


def assert_silent(code: int, out: str) -> None:
    assert code == 0, f"exit {code}"
    assert out == "", f"printed {out!r}"


EXPLORE = {"subagent_type": "Explore", "prompt": "find the config loader", "description": "Find config",
           "run_in_background": True}


for alias in ("sonnet", "opus", "haiku", "fable"):
    @case(f"Explore without a model gets role.explorer.model = {alias}, the rest of the input kept, no permission decision")
    def _(alias=alias):
        code, out = call(EXPLORE, config(f"role.explorer.model = {alias}\n"))
        assert code == 0, code
        result = json.loads(out)
        assert list(result) == ["hookSpecificOutput"], result
        specific = result["hookSpecificOutput"]
        assert specific["hookEventName"] == "PreToolUse", specific
        assert specific["updatedInput"] == {**EXPLORE, "model": alias}, specific["updatedInput"]
        assert "permissionDecision" not in specific and "permissionDecision" not in result, result


@case("the other keys of the input (prompt, description, run_in_background) come back unchanged")
def _():
    code, out = call(EXPLORE, config("role.explorer.model = sonnet\n"))
    updated = json.loads(out)["hookSpecificOutput"]["updatedInput"]
    for key in ("prompt", "description", "run_in_background"):
        assert updated[key] == EXPLORE[key], (key, updated)
    assert set(updated) == set(EXPLORE) | {"model"}, updated


SONNET = config("role.explorer.model = sonnet\n")


@case("a call that already names a model is left alone")
def _():
    assert_silent(*call({**EXPLORE, "model": "opus"}, SONNET))


for kind in ("general-purpose", "Plan"):
    @case(f"subagent_type {kind} is left alone")
    def _(kind=kind):
        assert_silent(*call({**EXPLORE, "subagent_type": kind}, SONNET))


@case("a call with no subagent_type is left alone")
def _():
    assert_silent(*call({"prompt": "x", "description": "y"}, SONNET))


@case("role.explorer.model unset (empty config, missing file) does nothing")
def _():
    assert_silent(*call(EXPLORE, config("role.judge = codex exec\n")))
    assert_silent(*call(EXPLORE, config(None)))


@case("a value that is not an alias is not written")
def _():
    assert_silent(*call(EXPLORE, config("role.explorer.model = claude-x\n")))


@case("no tool_input does nothing")
def _():
    assert_silent(*call(None, SONNET))


@case("stdin that is not JSON, or is empty, does nothing and exits 0")
def _():
    assert_silent(*run("not json {", SONNET))
    assert_silent(*run("", SONNET))


# ---- worker rules: opt-in through worker.rules.types ----

RULES = HERE.parent / "docs" / "worker-rules.md"
MARKER = f"Read {RULES} first; it binds this task."
WORKER = {"subagent_type": "implementer", "prompt": "add the flag", "description": "Add flag"}


def updated_input(out: str) -> dict:
    result = json.loads(out)
    assert list(result) == ["hookSpecificOutput"], result
    specific = result["hookSpecificOutput"]
    assert specific["hookEventName"] == "PreToolUse" and "permissionDecision" not in specific, specific
    return specific["updatedInput"]


@case("the rules file the marker points at exists, at an absolute path")
def _():
    assert RULES.is_file() and RULES.is_absolute(), RULES


@case("worker.rules.types unset (no key, empty value, missing file): no call is touched, nothing is printed")
def _():
    for text in ("role.explorer.model = sonnet\n", "worker.rules.types =\n", "worker.rules.types = # none\n", None):
        cfg = config(text)
        for tool_input in (WORKER, {**WORKER, "subagent_type": "general-purpose"}, {"prompt": "x"}):
            assert_silent(*call(tool_input, cfg))


@case("a listed type gets the marker line, a blank line and the original prompt; the other keys are unchanged")
def _():
    code, out = call(WORKER, config("worker.rules.types = implementer\n"))
    assert code == 0, code
    got = updated_input(out)
    assert got == {**WORKER, "prompt": f"{MARKER}\n\n{WORKER['prompt']}"}, got


@case("a type that is not listed is left alone, and a name must match exactly (no prefix, no case folding)")
def _():
    cfg = config("worker.rules.types = implementer\n")
    for kind in ("general-purpose", "Plan", "implementer-2", "Implementer", "impl"):
        assert_silent(*call({**WORKER, "subagent_type": kind}, cfg))


@case("a prompt that already starts with the marker line is left alone (idempotent), and the result of a run is stable")
def _():
    cfg = config("worker.rules.types = implementer\n")
    assert_silent(*call({**WORKER, "prompt": f"{MARKER}\n\nadd the flag"}, cfg))
    once = updated_input(call(WORKER, cfg)[1])
    assert_silent(*call(once, cfg))
    assert once["prompt"].count(MARKER) == 1, once


@case("the marker has to start the prompt: a prompt that only mentions the line further on still gets one")
def _():
    prompt = f"note: {MARKER}"
    got = updated_input(call({**WORKER, "prompt": prompt}, config("worker.rules.types = implementer\n"))[1])
    assert got["prompt"] == f"{MARKER}\n\n{prompt}", got


@case("Explore listed in the key gets both the model and the marker in one updatedInput")
def _():
    got = updated_input(call(EXPLORE, config("role.explorer.model = haiku\nworker.rules.types = Explore\n"))[1])
    assert got == {**EXPLORE, "model": "haiku", "prompt": f"{MARKER}\n\n{EXPLORE['prompt']}"}, got


@case("Explore listed with no model configured, or with a model of its own, gets the marker only")
def _():
    got = updated_input(call(EXPLORE, config("worker.rules.types = Explore\n"))[1])
    assert got == {**EXPLORE, "prompt": f"{MARKER}\n\n{EXPLORE['prompt']}"}, got
    both = config("role.explorer.model = haiku\nworker.rules.types = Explore\n")
    got = updated_input(call({**EXPLORE, "model": "opus"}, both)[1])
    assert got["model"] == "opus" and got["prompt"].startswith(MARKER), got


@case("Explore not listed keeps only its model; a listed type is not given a model")
def _():
    cfg = config("role.explorer.model = haiku\nworker.rules.types = implementer\n")
    assert updated_input(call(EXPLORE, cfg)[1]) == {**EXPLORE, "model": "haiku"}
    assert "model" not in updated_input(call(WORKER, cfg)[1])


for text in ("worker.rules.types = implementer,Plan\n", "worker.rules.types =   Plan ,  implementer  \n",
             "worker.rules.types = ,Plan,, implementer,\n", 'worker.rules.types = "Plan, implementer"\n',
             "worker.rules.types = general-purpose, implementer, Plan  # lanes\n"):
    @case(f"several names with spaces, empty items, quotes or a comment are read: {text.strip()}")
    def _(text=text):
        cfg = config(text)
        for kind in ("implementer", "Plan"):
            got = updated_input(call({**WORKER, "subagent_type": kind}, cfg)[1])
            assert got["prompt"] == f"{MARKER}\n\n{WORKER['prompt']}", (kind, got)
        assert_silent(*call({**WORKER, "subagent_type": "Explore"}, cfg))


@case("a namespaced type name (plugin:agent) is matched as written")
def _():
    cfg = config("worker.rules.types = plumb:pr-refuter\n")
    assert updated_input(call({**WORKER, "subagent_type": "plumb:pr-refuter"}, cfg)[1])["prompt"].startswith(MARKER)
    assert_silent(*call({**WORKER, "subagent_type": "pr-refuter"}, cfg))


@case("a listed call with no prompt, or a prompt that is not a string, is left alone")
def _():
    cfg = config("worker.rules.types = implementer\n")
    assert_silent(*call({"subagent_type": "implementer", "description": "x"}, cfg))
    assert_silent(*call({"subagent_type": "implementer", "prompt": ["a"]}, cfg))
    assert_silent(*call({"subagent_type": "implementer", "prompt": None}, cfg))


@case("the rules file missing means no change to the prompt (a copy of the hook with no docs/ beside it); the model still goes in")
def _():
    plugin = ROOT / "plugin-without-rules"
    (plugin / "scripts").mkdir(parents=True)
    for name in ("agent-route.py", "plumb-config.sh"):
        (plugin / "scripts" / name).write_text((HERE / name).read_text())
    hook = plugin / "scripts" / "agent-route.py"
    cfg = config("role.explorer.model = sonnet\nworker.rules.types = implementer, Explore\n")
    assert_silent(*call(WORKER, cfg, hook))
    assert updated_input(call(EXPLORE, cfg, hook)[1]) == {**EXPLORE, "model": "sonnet"}


@case("malformed stdin or an odd tool_input with the key set does nothing and exits 0")
def _():
    cfg = config("worker.rules.types = implementer\n")
    for stdin in ("not json {", "", "[]", '{"tool_input": "implementer"}', '{"tool_input": null}'):
        assert_silent(*run(stdin, cfg))
    assert_silent(*call(None, cfg))
    assert_silent(*call({"subagent_type": ["implementer"], "prompt": "x"}, cfg))


# ---- pane route: opt-in through pane.route.types and pane.session.env ----

PANE = {
    "pane.route.types": "implementer, general-purpose",
    "pane.session.env": SESSION_ENV,
    "pane.driver": "pane-driver",
    "role.implementer": "lane-agent --interactive",
    "pane.launch": "pane-driver start --env PLUMB_LANE=1 -- lane-agent <brief path>",
    "pane.wait": "pane-driver wait <lane name>",
}
INSIDE = {SESSION_ENV: "session-1"}
SKIPPED = {**WORKER, "prompt": "add the flag\npane: skip: read-only search"}


def pane_config(**changes: str | None) -> Path:
    """PANE as a config file. A keyword is a key with `_` for `.`; None drops the key."""
    keys = dict(PANE)
    for name, value in changes.items():
        key = name.replace("_", ".")
        if value is None:
            del keys[key]
        else:
            keys[key] = value
    return config("".join(f"{key} = {value}\n" for key, value in keys.items()))


def refusal(out: str) -> str:
    assert out.count("\n") == 1, f"not exactly one line: {out!r}"
    result = json.loads(out)
    assert list(result) == ["hookSpecificOutput"], result
    specific = result["hookSpecificOutput"]
    assert set(specific) == {"hookEventName", "permissionDecision", "permissionDecisionReason"}, specific
    assert specific["hookEventName"] == "PreToolUse" and specific["permissionDecision"] == "deny", specific
    reason = specific["permissionDecisionReason"]
    assert isinstance(reason, str) and "\n" not in reason, reason
    return reason


def assert_falls_through(tool_input, changes: dict | None = None, extra: dict[str, str] | None = None) -> None:
    """Behaviours 1 and 2 run: with the type also in worker.rules.types, the marker comes back."""
    cfg = pane_config(worker_rules_types="implementer, general-purpose, Plan", **(changes or {}))
    code, out = call(tool_input, cfg, extra=INSIDE if extra is None else extra)
    assert code == 0, code
    assert updated_input(out) == {**tool_input, "prompt": f"{MARKER}\n\n{tool_input['prompt']}"}, out


@case("the four pane keys unset: listed and unlisted types behave as before and no permissionDecision appears")
def _():
    cfg = config("pane.driver = pane-driver\nrole.implementer = lane-agent\nworker.rules.types = implementer\n"
                 "role.explorer.model = haiku\n")
    code, out = call(WORKER, cfg, extra=INSIDE)
    assert code == 0 and "permissionDecision" not in out, (code, out)
    assert out == json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": {
        **WORKER, "prompt": f"{MARKER}\n\n{WORKER['prompt']}"}}}) + "\n", out
    assert updated_input(call(EXPLORE, cfg, extra=INSIDE)[1]) == {**EXPLORE, "model": "haiku"}
    assert_silent(*call({**WORKER, "subagent_type": "general-purpose"}, cfg, extra=INSIDE))


@case("a listed type is refused when every condition holds: one JSON object, the three fields, the config in the reason")
def _():
    for kind in ("implementer", "general-purpose"):
        code, out = call({**WORKER, "subagent_type": kind}, pane_config(), extra=INSIDE)
        assert code == 0, code
        reason = refusal(out)
        assert reason == (
            f"plumb: this session can drive panes (pane.driver = pane-driver, ${SESSION_ENV} is set), "
            f"so {kind} work starts as a visible lane, not a subagent. "
            f"Write the brief to a file and start role.implementer in the task's worktree: {PANE['pane.launch']} "
            f"Wait: {PANE['pane.wait']} "
            "Independent pieces get one lane each, in separate worktrees, started in the same reply. "
            "If a subagent is right here (the owner asked for one, or the work is short and read-only), send the "
            "call again with a line `pane: skip: <reason>` in the prompt and say the skip in your reply."), reason


@case("a refused call gets neither the model nor the marker: behaviours 1 and 2 are not applied")
def _():
    cfg = pane_config(pane_route_types="Explore", worker_rules_types="Explore", role_explorer_model="haiku")
    reason = refusal(call(EXPLORE, cfg, extra=INSIDE)[1])
    assert "so Explore work" in reason, reason


@case("pane.launch unset: the reason carries the role.implementer value instead")
def _():
    reason = refusal(call(WORKER, pane_config(pane_launch=None), extra=INSIDE)[1])
    assert ("Write the brief to a file and start role.implementer (lane-agent --interactive) in the task's "
            "worktree through the pane driver, following its installed instructions. Wait: ") in reason, reason
    assert PANE["pane.launch"] not in reason, reason


@case("pane.wait unset: no Wait: sentence")
def _():
    reason = refusal(call(WORKER, pane_config(pane_wait=None), extra=INSIDE)[1])
    assert "Wait:" not in reason and f"{PANE['pane.launch']} Independent pieces" in reason, reason


@case("an unlisted type is left to behaviours 1 and 2, and a name must match exactly")
def _():
    assert_falls_through({**WORKER, "subagent_type": "Plan"})
    for kind in ("implementer-2", "Implementer", "impl"):
        assert_silent(*call({**WORKER, "subagent_type": kind}, pane_config(), extra=INSIDE))


@case("a listed call with no prompt or a non-string prompt, or a non-string type, is left alone")
def _():
    for tool_input in ({"subagent_type": "implementer"}, {"subagent_type": "implementer", "prompt": None},
                       {"subagent_type": "implementer", "prompt": ["a"]}, {"subagent_type": ["implementer"], "prompt": "x"}):
        assert_silent(*call(tool_input, pane_config(), extra=INSIDE))


for key in ("pane_driver", "role_implementer", "pane_session_env", "pane_route_types"):
    for value in (None, ""):
        @case(f"{key.replace('_', '.')} {'unset' if value is None else 'empty'}: left to behaviours 1 and 2")
        def _(key=key, value=value):
            assert_falls_through(WORKER, {key: value})


@case("the variable pane.session.env names is unset: left to behaviours 1 and 2")
def _():
    assert_falls_through(WORKER, extra={})


@case("the variable pane.session.env names is empty: left to behaviours 1 and 2")
def _():
    assert_falls_through(WORKER, extra={SESSION_ENV: ""})


@case("PLUMB_LANE set: a lane's own subagent is left to behaviours 1 and 2; PLUMB_LANE empty does not count")
def _():
    assert_falls_through(WORKER, extra={**INSIDE, "PLUMB_LANE": "1"})
    refusal(call(WORKER, pane_config(), extra={**INSIDE, "PLUMB_LANE": ""})[1])


@case("a prompt with a `pane: skip: <reason>` line is left to behaviours 1 and 2, indented or not")
def _():
    for prompt in ("pane: skip: read-only search", "add the flag\npane: skip: read-only search",
                   "add the flag\n   pane: skip: owner asked\nmore"):
        assert_falls_through({**WORKER, "prompt": prompt})
    assert_silent(*call(SKIPPED, pane_config(), extra=INSIDE))


@case("the skip line after the worker-rules marker counts, and the marker is still added when it is missing")
def _():
    cfg = pane_config(worker_rules_types="implementer")
    assert updated_input(call(SKIPPED, cfg, extra=INSIDE)[1]) == {**SKIPPED, "prompt": f"{MARKER}\n\n{SKIPPED['prompt']}"}
    assert_silent(*call({**SKIPPED, "prompt": f"{MARKER}\n\n{SKIPPED['prompt']}"}, cfg, extra=INSIDE))
    refusal(call({**WORKER, "prompt": f"{MARKER}\n\nadd the flag"}, cfg, extra=INSIDE)[1])


@case("`pane: skip:` with no reason, or the phrase in the middle of a line, is not a skip")
def _():
    for prompt in ("pane: skip:", "pane: skip: ", "pane: skip:   \nadd the flag", "pane: skip: \nadd the flag",
                   "please pane: skip: x", "`pane: skip: x`"):
        refusal(call({**WORKER, "prompt": prompt}, pane_config(), extra=INSIDE)[1])


@case("a skip line may be led by tabs and spaces")
def _():
    assert_falls_through({**WORKER, "prompt": "add the flag\n\t  pane: skip: owner asked"})


@case("a skip line inside a fenced or indented example counts as a skip (known, left as is)")
def _():
    for prompt in ("This is example input:\n```text\npane: skip: fixture only\n```\nDo not opt out.",
                   "This is example input:\n\n    pane: skip: fixture only\n\nDo not opt out."):
        assert_falls_through({**WORKER, "prompt": prompt})


@case("CRLF line endings: a skip line led by a tab and a space counts")
def _():
    assert_falls_through({**WORKER, "prompt": "x\r\n\t pane: skip: reason\r\n"})


@case("CRLF line endings: a carriage return is not a reason, and the reason on the next line does not count")
def _():
    refusal(call({**WORKER, "prompt": "pane: skip: \r\nreason"}, pane_config(), extra=INSIDE)[1])


BLANK_LINES = {"subagent_type": "Explore", "prompt": "\n" * 100000 + "x"}


def printed(specific: dict) -> str:
    return json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", **specific}}) + "\n"


# The timeout is not a latency promise: the quadratic skip pattern took about 25 s on this input.
@case("100,000 blank lines, feature off: the exact model update (the 5 s bound guards a 300-fold regression, not latency)")
def _():
    code, out = call(BLANK_LINES, config("role.explorer.model = haiku\n"), extra=INSIDE, timeout=5)
    assert code == 0, code
    assert out == printed({"updatedInput": {**BLANK_LINES, "model": "haiku"}}), out[:200]


@case("100,000 blank lines, listed type: the exact refusal (the 5 s bound guards a 300-fold regression, not latency)")
def _():
    code, out = call(BLANK_LINES, pane_config(pane_route_types="Explore"), extra=INSIDE, timeout=5)
    assert code == 0, code
    assert out == printed({"permissionDecision": "deny", "permissionDecisionReason": (
        f"plumb: this session can drive panes (pane.driver = pane-driver, ${SESSION_ENV} is set), "
        "so Explore work starts as a visible lane, not a subagent. "
        f"Write the brief to a file and start role.implementer in the task's worktree: {PANE['pane.launch']} "
        f"Wait: {PANE['pane.wait']} "
        "Independent pieces get one lane each, in separate worktrees, started in the same reply. "
        "If a subagent is right here (the owner asked for one, or the work is short and read-only), send the "
        "call again with a line `pane: skip: <reason>` in the prompt and say the skip in your reply.")}), out[:200]


@case("no pane keys: a prompt that carries a skip line gets exactly the base behaviour")
def _():
    cfg = config("worker.rules.types = implementer\n")
    code, out = call(SKIPPED, cfg, extra=INSIDE)
    assert code == 0, code
    assert out == printed({"updatedInput": {**SKIPPED, "prompt": f"{MARKER}\n\n{SKIPPED['prompt']}"}}), out


def scans(cfg: Path) -> list[str]:
    """The prompts whose lines the hook, loaded in this process, looked at for a skip line."""
    spec = importlib.util.spec_from_file_location("agent_route_in_process", HOOK)
    route = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(route)
    seen: list[str] = []
    real = route.has_skip_line
    route.has_skip_line = lambda prompt: seen.append(prompt) or real(prompt)
    before = dict(os.environ)
    os.environ.pop("PLUMB_LANE", None)
    os.environ.update({"PLUMB_CONFIG": str(cfg), **INSIDE})
    try:
        route.pane_refusal("implementer", SKIPPED["prompt"])
    finally:
        os.environ.clear()
        os.environ.update(before)
    return seen


@case("the prompt's lines are looked at only when the config says the rule could apply")
def _():
    assert scans(config("worker.rules.types = implementer\n")) == []
    assert scans(pane_config(pane_route_types="Plan")) == []
    assert scans(pane_config(pane_session_env=None)) == []
    assert scans(pane_config()) == [SKIPPED["prompt"]]


@case("malformed stdin or an odd tool_input with the pane keys set prints nothing and exits 0")
def _():
    cfg = pane_config()
    for stdin in ("not json {", "", "[]", '{"tool_input": "implementer"}', '{"tool_input": null}'):
        assert_silent(*run(stdin, cfg, extra=INSIDE))
    assert_silent(*call(None, cfg, extra=INSIDE))


HOOK_COMMAND ='python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agent-route.py" || true'


@case("hooks.json points the PreToolUse matcher Agent at this script, which is executable")
def _():
    data = json.loads((HERE.parent / "hooks" / "hooks.json").read_text())
    entry = data["hooks"]["PreToolUse"][0]
    assert entry["matcher"] == "Agent" and entry["hooks"] == [{"type": "command", "command": HOOK_COMMAND}], entry
    assert os.access(HOOK, os.X_OK)


@case("the hooks.json command exits 0 and prints nothing when the script does not exist (a PreToolUse exit 2 would stop the call)")
def _():
    data = json.loads((HERE.parent / "hooks" / "hooks.json").read_text())
    command = data["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    missing = ROOT / "no-such-plugin-root"
    assert not missing.exists()
    event = json.dumps({"tool_name": "Agent", "tool_input": EXPLORE})
    out = subprocess.run(["bash", "-c", command.replace("${CLAUDE_PLUGIN_ROOT}", str(missing))], input=event,
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0 and out.stdout == "", (out.returncode, out.stdout, out.stderr)
    # Control: the same command with the real plugin root does route the call.
    real = subprocess.run(["bash", "-c", command.replace("${CLAUDE_PLUGIN_ROOT}", str(HERE.parent))], input=event,
                          capture_output=True, text=True, timeout=30, env={**os.environ, "PLUMB_CONFIG": str(SONNET)})
    assert json.loads(real.stdout)["hookSpecificOutput"]["updatedInput"]["model"] == "sonnet", real


subprocess.run(["rm", "-rf", str(ROOT)])
print()
if FAILED:
    print(f"{len(FAILED)} case(s) NG")
    sys.exit(1)
print("all ok")
