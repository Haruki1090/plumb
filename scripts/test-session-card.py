#!/usr/bin/env python3
"""Regression suite for the SessionStart session card (scripts/session-card.py).

    python3 -B scripts/test-session-card.py

One `ok` / `NG` line per case; exit 1 when any case is NG. The hook reads a throwaway config
(PLUMB_CONFIG) or the fixture scripts/fixtures/session-card.config. No network and no `claude`.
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
CARD = HERE / "session-card.py"
FIXTURE = HERE / "fixtures" / "session-card.config"
ROOT = Path(tempfile.mkdtemp(prefix="plumb-session-card-test-"))
FAILED: list[str] = []

_spec = importlib.util.spec_from_file_location("agent_route_under_test", HERE / "agent-route.py")
ROUTE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ROUTE)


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


def run3(cfg: Path, *args: str, env: dict[str, str] | None = None, stdin: str = "{}") -> tuple[int, str, str]:
    full = {k: v for k, v in os.environ.items() if k not in ("PLUMB_SESSION_CARD", "PLUMB_LANE", "PLUMB_RUNTIME", "CODEX_THREAD_ID")}
    full.update({"PLUMB_RUNTIME": "claude", "PLUMB_CONFIG": str(cfg), **(env or {})})
    out = subprocess.run([sys.executable, str(CARD), *args], cwd=ROOT, input=stdin, capture_output=True, text=True,
                         env=full, timeout=30)
    return out.returncode, out.stdout, out.stderr


def run(cfg: Path, *args: str, env: dict[str, str] | None = None) -> tuple[int, str]:
    code, out, _ = run3(cfg, *args, env=env)
    return code, out


def text(cfg: Path, **env: str) -> str:
    code, out = run(cfg, "--text", env=env)
    assert code == 0, f"exit {code}"
    return out


@case("Codex uses native roles, with configured bulk and no Claude implementation command")
def _():
    card = text(FIXTURE, PLUMB_RUNTIME="codex")
    for name in ("plumb_worker", "plumb_explorer", "plumb_judge", "plumb_verifier", "bulk-cli", "judge-cli"):
        assert name in card, name
    for name in ("worker-cli", "subagent_type", "sonnet", "general-purpose"):
        assert name not in card, name
    assert "plumb_bulk" in text(config(""), PLUMB_RUNTIME="codex")
    assert "worker-cli" in text(FIXTURE, CODEX_THREAD_ID="nested", PLUMB_RUNTIME="claude")
    assert "Effort budget: small" in text(config("effort.budget = small"))
    assert "Effort budget:" not in text(config("effort.budget = typo"))


@case("automatic runtime detection prefers installed cache over inherited thread variables")
def _():
    import runpy
    from unittest.mock import patch
    detect = runpy.run_path(str(CARD))["is_codex"]
    with patch.dict(os.environ, {"CODEX_HOME": "/x", "CLAUDE_CONFIG_DIR": "/y"}, clear=True):
        with patch.dict(detect.__globals__, {"ROOT": "/x/plugins/cache/plumb"}):
            assert detect()
        os.environ["CODEX_THREAD_ID"] = "nested"
        with patch.dict(detect.__globals__, {"ROOT": "/y/plugins/cache/plumb"}):
            assert not detect()
        with patch.dict(detect.__globals__, {"ROOT": "/checkout"}):
            assert detect()


@case("empty config: a card with every role unset and no worker block")
def _():
    card = text(config(""))
    assert card.startswith("plumb session card (plumb "), card[:60]
    assert "- judge: unset; the main session stands in and says no other family checked it" in card
    assert "- architect: unset; the main session stands in\n" in card
    assert '- implementer: Agent on the main session\'s model\n' in card
    assert '- explorer: Agent subagent_type "Explore" (main session\'s model)\n' in card
    assert "- pane driver: unset; run long commands in the foreground\n" in card
    assert "A prompt to subagent type" not in card and ROUTE.MARKER not in card
    assert "model; pass the role's model above.\nClose each task" in card, "block left a gap"


@case("full fixture config: every role resolved, worker block present")
def _():
    card = text(FIXTURE)
    for line in (
        "- implementer: `worker-cli --tier y` started in a new pane through pane-driver, prompted with a brief file; "
        'if the pane route is unusable, Agent with model "tier-y"',
        '- explorer: Agent subagent_type "Explore", model "sonnet"',
        "- judge: `judge-cli --tier a`",
        "- architect: `design-cli --tier b`",
        "- final: `final-cli --tier b`",
        "- complex: `deep-cli --tier c`",
        "- draft: `draft-cli --tier d`",
        "- bulk: `bulk-cli --tier e`",
        "- pane driver: pane-driver",
        "A prompt to subagent type general-purpose, implementer opens with this line and a blank line. "
        "Write it yourself; the hook only backs it up:",
    ):
        assert line in card, f"missing: {line}"
    assert f"built from {FIXTURE} when" in card
    assert all(not line.endswith(" ") for line in card.split("\n")), "trailing space"


@case("entry: a visible playbook line, the playbooks directory with the plugin root, and every named playbook exists")
def _():
    card = text(FIXTURE)
    plumb_root = HERE.parent
    assert "write one visible line: `playbook: <file>`" in card, card
    assert "`playbook: skip: <reason>` only for a one-line change, non-engineering work, or a repo-owned procedure" in card, card
    assert f"\nPlaybooks in {plumb_root}/playbooks/:\n" in card, "playbooks directory line"
    assert "Go straight to these" not in card and "Before non-trivial engineering work" not in card
    names = ("fixing-a-bug.md", "investigation.md", "shaping-the-work.md", "refactoring.md", "writing-tests.md", "perf-issue.md", "writing-a-plan.md")
    for name in names:
        assert f": {name}\n" in card, f"card does not name {name}"
        assert (plumb_root / "playbooks" / name).is_file(), f"playbooks/{name} does not exist"
    assert f"- anything else: {plumb_root}/SKILL.md lists every playbook\n" in card
    for skill in ("plumb:catch-up", "plumb:open-pr", "plumb:pr-review", "plumb:verify", "plumb:lead"):
        assert skill in card, skill
    assert f"Prose a person reads: {plumb_root}/docs/writing.md" in card


@case("implementer without a model: the pane route names the main session's model for the fallback")
def _():
    card = text(config("role.implementer = worker-cli\npane.driver = pane-driver\n"))
    assert "if the pane route is unusable, Agent on the main session's model" in card, card


@case("implementer with no pane driver: Agent with the configured model")
def _():
    card = text(config("role.implementer = worker-cli\nrole.implementer.model = tier-y\n"))
    assert '- implementer: Agent with model "tier-y"\n' in card, card


@case("explorer model that is not an alias is ignored")
def _():
    assert '- explorer: Agent subagent_type "Explore" (main session\'s model)' in text(config("role.explorer.model = tier-x\n"))


@case("marker line in the card equals agent-route.py's MARKER")
def _():
    card = text(FIXTURE)
    assert ("\n" + ROUTE.MARKER + "\n") in card, "marker line not found whole on its own line"
    assert ROUTE.RULES in card


@case("worker block omitted when worker.rules.types is unset or empty")
def _():
    for body in ("role.judge = judge-cli\n", "worker.rules.types =\n"):
        card = text(config(body))
        assert ROUTE.MARKER not in card
        assert "A prompt to subagent type" not in card
        assert "\n\n\n" not in card


@case("off switch: PLUMB_SESSION_CARD=off prints nothing, exit 0")
def _():
    for args, want in ((("--text",), "plumb session card is off (PLUMB_SESSION_CARD=off)\n"), ((), "")):
        code, out, err = run3(FIXTURE, *args, env={"PLUMB_SESSION_CARD": "off"})
        assert (code, out, err) == (0, "", want), (code, out, err)


@case("off switch: session.card = off prints nothing, exit 0")
def _():
    for args, want in ((("--text",), "plumb session card is off (session.card = off)\n"), ((), "")):
        code, out, err = run3(config("session.card = off   # not wanted here\nrole.judge = judge-cli\n"), *args)
        assert (code, out, err) == (0, "", want), (code, out, err)


@case("any other session.card value leaves the card on")
def _():
    assert text(config("session.card = on\n")).startswith("plumb session card")


@case("--status names the switch or the byte count")
def _():
    _, out = run(config("session.card = off\n"), "--status")
    assert out.strip() == "off (session.card = off)", out
    _, out = run(FIXTURE, "--status", env={"PLUMB_SESSION_CARD": "off"})
    assert out.strip() == "off (PLUMB_SESSION_CARD=off)", out
    _, out = run(FIXTURE, "--status")
    assert out.strip() == f"on ({len(text(FIXTURE).encode())} bytes)", out


@case("PLUMB_CONFIG at a missing file: exit 0 and a card")
def _():
    code, out = run(config(None), "--text")
    assert code == 0 and out.startswith("plumb session card"), (code, out[:80])
    assert "- judge: unset; the main session stands in" in out


@case("unreadable config: no card in hook mode or --text, --status says why")
def _():
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        print("  skip unreadable config: running as root, which can read a mode 000 file")
        return
    cfg = config("role.judge = judge-cli\n")
    cfg.chmod(0o000)
    try:
        for args in ((), ("--text",)):
            code, out = run(cfg, *args)
            assert (code, out) == (0, ""), (args, code, out)
        _, out = run(cfg, "--status")
        assert out.startswith("off (config unreadable"), out
    finally:
        cfg.chmod(0o600)


@case("hook mode: one JSON object, hookEventName SessionStart, additionalContext is the card")
def _():
    code, out = run(FIXTURE)
    assert code == 0
    data = json.loads(out)
    assert list(data) == ["hookSpecificOutput"], list(data)
    body = data["hookSpecificOutput"]
    assert body["hookEventName"] == "SessionStart"
    assert body["additionalContext"] == text(FIXTURE)
    assert len(out.strip().split("\n")) == 1, "hook output must be one line of JSON"


@case("a broken install (unreadable agent-route.py) prints nothing and exits 0")
def _():
    copy = ROOT / "broken" / "scripts"
    copy.mkdir(parents=True)
    (copy / "session-card.py").write_text(CARD.read_text())
    out = subprocess.run([sys.executable, str(copy / "session-card.py")], capture_output=True, text=True,
                         env={**os.environ, "PLUMB_CONFIG": str(FIXTURE)}, timeout=30)
    assert (out.returncode, out.stdout) == (0, ""), (out.returncode, out.stdout)


@case("the version comes from .claude-plugin/plugin.json")
def _():
    version = json.loads((HERE.parent / ".claude-plugin" / "plugin.json").read_text())["version"]
    assert f"(plumb {version}; built from" in text(FIXTURE)


@case("PLUMB_LANE set: hook mode prints nothing and exits 0; --text still prints; empty PLUMB_LANE is ignored")
def _():
    assert run(FIXTURE, env={"PLUMB_LANE": "1"}) == (0, "")
    assert text(FIXTURE, PLUMB_LANE="1").startswith("plumb session card")
    code, out = run(FIXTURE, env={"PLUMB_LANE": ""})
    assert code == 0 and json.loads(out)["hookSpecificOutput"]["hookEventName"] == "SessionStart"


@case("--remind: one JSON line, UserPromptSubmit event, reminder under 300 bytes naming playbook and catch-up")
def _():
    code, out, _ = run3(FIXTURE, "--remind", stdin=json.dumps({"prompt": "now fix the failing tests"}))
    assert code == 0 and out.count("\n") == 1, (code, out)
    body = json.loads(out)["hookSpecificOutput"]
    assert body["hookEventName"] == "UserPromptSubmit", body
    msg = body["additionalContext"]
    assert len(msg.encode("utf-8")) <= 300, len(msg.encode("utf-8"))
    assert "playbook: <file>" in msg and "`plumb:catch-up`, not a skip" in msg and "Otherwise continue the current task." in msg, msg


@case("--remind: suppressed by off switches, PLUMB_LANE, unreadable config, and brief prompts on line 1")
def _():
    for args, env in ((FIXTURE, {"PLUMB_SESSION_CARD": "off"}),
                      (config("session.card = off\n"), {}),
                      (FIXTURE, {"PLUMB_LANE": "1"})):
        assert run3(args, "--remind", env=env, stdin=json.dumps({"prompt": "fix bug"}))[:2] == (0, ""), (args, env)
    if not (hasattr(os, "geteuid") and os.geteuid() == 0):
        unreadable = config("role.judge = judge-cli\n")
        unreadable.chmod(0o000)
        try:
            assert run3(unreadable, "--remind", stdin=json.dumps({"prompt": "fix bug"}))[:2] == (0, "")
        finally:
            unreadable.chmod(0o600)
    for prompt in ("Read /p/docs/worker-rules.md first; it binds this task.\n\nFix x",
                   "# Lane 2: fix parser\n\n## Range"):
        assert run3(FIXTURE, "--remind", stdin=json.dumps({"prompt": prompt}))[:2] == (0, ""), prompt
    code, out, _ = run3(FIXTURE, "--remind", stdin=json.dumps({"prompt": "edit docs\nmentions worker-rules.md on line 2"}))
    assert code == 0 and json.loads(out)["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit", out
    for raw in ("not json {", "", "[]"):
        assert run3(FIXTURE, "--remind", stdin=raw)[:2] == (0, ""), raw


@case("hooks.json wires UserPromptSubmit to session-card.py --remind || true and never fails when script is missing")
def _():
    data = json.loads((HERE.parent / "hooks" / "hooks.json").read_text())
    command = data["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
    assert command == 'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/session-card.py" --remind || true', command
    missing = ROOT / "no-such-plugin-root"
    assert not missing.exists()
    out = subprocess.run(["bash", "-c", command.replace("${CLAUDE_PLUGIN_ROOT}", str(missing))],
                         input=json.dumps({"prompt": "hi"}), capture_output=True, text=True, timeout=30)
    assert (out.returncode, out.stdout) == (0, ""), (out.returncode, out.stdout, out.stderr)


@case("project contract injection: session card appends active gates, boundaries and code_policy in a repo")
def _():
    try:
        import tomllib  # noqa: F401
    except ImportError:
        return
    repo = ROOT / "contract-repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / ".plumb").mkdir()
    (repo / ".plumb" / "project.toml").write_text(
        'schema = 1\n[gates]\nfast = "echo ok"\nfull = "echo full"\n'
        '[boundaries]\nmode = "enforce"\n[[boundaries.rule]]\nid = "r"\nfrom = "a/**"\nforbid = ["b/**"]\n'
        '[code_policy]\nmode = "report"\n',
        encoding="utf-8",
    )
    full = {k: v for k, v in os.environ.items() if k not in ("PLUMB_SESSION_CARD", "PLUMB_LANE", "PLUMB_RUNTIME", "CODEX_THREAD_ID")}
    full["PLUMB_CONFIG"] = str(FIXTURE)
    done = subprocess.run([sys.executable, str(CARD), "--text"], cwd=repo, capture_output=True, text=True,
                          env=full, timeout=30)
    assert done.returncode == 0, done.stderr
    assert "Project contract (.plumb/project.toml) deterministic checks: plumb-gates run <fast|full>; plumb-boundaries report (enforce); plumb-code-policy report (report)." in done.stdout, done.stdout

    # Invalid contract surfaces an explicit warning instead of failing silently
    (repo / ".plumb" / "project.toml").write_text("schema = 99\n", encoding="utf-8")
    done = subprocess.run([sys.executable, str(CARD), "--text"], cwd=repo, capture_output=True, text=True,
                          env=full, timeout=30)
    assert done.returncode == 0 and "Project contract (.plumb/project.toml): INVALID" in done.stdout, done.stdout


if FAILED:
    print(f"{len(FAILED)} case(s) failed")
    sys.exit(1)
print("all cases passed")
