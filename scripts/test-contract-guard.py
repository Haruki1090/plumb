#!/usr/bin/env python3
"""Regression suite for the contract guard hooks (scripts/contract-guard.py).

    python3 -B scripts/test-contract-guard.py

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
GUARD = HERE / "contract-guard.py"
ROOT = Path(tempfile.mkdtemp(prefix="plumb-contract-guard-test-"))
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


def make_repo() -> Path:
    _seq[0] += 1
    repo = ROOT / f"repo-{_seq[0]}"
    repo.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    return repo


def make_cfg(text: str = "") -> Path:
    _seq[0] += 1
    cfg = ROOT / f"cfg-{_seq[0]}"
    cfg.write_text(text, encoding="utf-8")
    return cfg


def run_guard(cwd: Path, *args: str, cfg: Path | None = None, env: dict[str, str] | None = None,
              stdin: str = "{}") -> tuple[int, str, str]:
    full = {k: v for k, v in os.environ.items() if k not in ("PLUMB_CONTRACT_GUARD", "PLUMB_LANE")}
    full["PLUMB_CONFIG"] = str(cfg if cfg is not None else make_cfg(""))
    if env:
        full.update(env)
    done = subprocess.run([sys.executable, "-B", str(GUARD), *args], cwd=cwd, input=stdin,
                          capture_output=True, text=True, env=full, timeout=30)
    return done.returncode, done.stdout, done.stderr


COMPLETE_CONTRACT = """\
schema = 1

[gates]
fast = "echo ok"

[boundaries]
mode = "report"

[code_policy]
mode = "report"
"""


@case("SessionStart: missing contract emits additionalContext naming plumb-contract-init")
def _():
    repo = make_repo()
    code, out, _ = run_guard(repo)
    assert code == 0 and out.count("\n") == 1, (code, out)
    body = json.loads(out)["hookSpecificOutput"]
    assert body["hookEventName"] == "SessionStart", body
    assert "plumb-contract-init --detect" in body["additionalContext"]
    assert "plumb-contract-init --write" in body["additionalContext"]


@case("SessionStart: incomplete contract names only missing tables and suggests --merge")
def _():
    repo = make_repo()
    (repo / ".plumb").mkdir()
    (repo / ".plumb" / "project.toml").write_text('schema = 1\n[gates]\nfast = "echo ok"\n', encoding="utf-8")
    code, out, _ = run_guard(repo)
    assert code == 0 and out.strip(), (code, out)
    ctx = json.loads(out)["hookSpecificOutput"]["additionalContext"]
    assert "boundaries, code_policy" in ctx and "gates" not in ctx.split("missing deterministic sections:")[1].split(".")[0], ctx
    assert "plumb-contract-init --write --merge" in ctx, ctx


@case("SessionStart: invalid contract warns with INVALID and reason")
def _():
    repo = make_repo()
    (repo / ".plumb").mkdir()
    (repo / ".plumb" / "project.toml").write_text("schema = 99\n", encoding="utf-8")
    code, out, _ = run_guard(repo)
    assert code == 0 and out.strip(), (code, out)
    ctx = json.loads(out)["hookSpecificOutput"]["additionalContext"]
    assert "INVALID" in ctx and "schema" in ctx, ctx


@case("SessionStart: complete contract (including mode = off opt-outs) stays completely silent")
def _():
    repo = make_repo()
    (repo / ".plumb").mkdir()
    (repo / ".plumb" / "project.toml").write_text(
        'schema = 1\n[gates]\nfast = "echo ok"\n[boundaries]\nmode = "off"\n[code_policy]\nmode = "off"\n',
        encoding="utf-8",
    )
    assert run_guard(repo)[:2] == (0, "")


@case("SessionStart: silent outside git, when PLUMB_LANE=1, or when off via env/config")
def _():
    non_git = ROOT / "not-a-repo"
    non_git.mkdir()
    assert run_guard(non_git)[:2] == (0, "")

    repo = make_repo()
    assert run_guard(repo, env={"PLUMB_LANE": "1"})[:2] == (0, "")
    assert run_guard(repo, env={"PLUMB_CONTRACT_GUARD": "off"})[:2] == (0, "")
    assert run_guard(repo, cfg=make_cfg("contract.guard = off\n"))[:2] == (0, "")


@case("PreToolUse advise mode: emits non-blocking additionalContext for product edit, silent for .plumb/ edit")
def _():
    repo = make_repo()
    src = repo / "src" / "app.ts"
    event = json.dumps({"tool_name": "Write", "tool_input": {"file_path": str(src)}})
    code, out, _ = run_guard(repo, "--pre-edit", stdin=event)
    assert code == 0 and out.count("\n") == 1, (code, out)
    body = json.loads(out)["hookSpecificOutput"]
    assert body["hookEventName"] == "PreToolUse", body
    assert "permissionDecision" not in body, body
    assert "plumb-contract-init --write" in body["additionalContext"], body

    # Editing .plumb/project.toml itself is always silent/allowed.
    contract_event = json.dumps({"tool_name": "Write", "tool_input": {"file_path": str(repo / ".plumb" / "project.toml")}})
    assert run_guard(repo, "--pre-edit", stdin=contract_event)[:2] == (0, "")


@case("PreToolUse strict mode: denies product edit when absent or invalid, allows .plumb/ edit, allows once created")
def _():
    repo = make_repo()
    cfg = make_cfg("contract.guard = strict\n")
    src_event = json.dumps({"tool_name": "Edit", "tool_input": {"file_path": str(repo / "src" / "index.ts")}})

    # Absent contract -> deny
    code, out, _ = run_guard(repo, "--pre-edit", cfg=cfg, stdin=src_event)
    assert code == 0 and out.count("\n") == 1, (code, out)
    body = json.loads(out)["hookSpecificOutput"]
    assert body["hookEventName"] == "PreToolUse", body
    assert body["permissionDecision"] == "deny", body
    assert "plumb-contract-init --write" in body["permissionDecisionReason"], body

    # Editing .plumb/project.toml in strict mode is ALLOWED so the agent can create it on the spot!
    plumb_event = json.dumps({"tool_name": "Write", "tool_input": {"file_path": str(repo / ".plumb" / "project.toml")}})
    assert run_guard(repo, "--pre-edit", cfg=cfg, stdin=plumb_event)[:2] == (0, "")

    # Invalid contract -> deny
    (repo / ".plumb").mkdir()
    (repo / ".plumb" / "project.toml").write_text("schema = 99\n", encoding="utf-8")
    code, out, _ = run_guard(repo, "--pre-edit", cfg=cfg, stdin=src_event)
    body = json.loads(out)["hookSpecificOutput"]
    assert body["permissionDecision"] == "deny" and "INVALID" in body["permissionDecisionReason"], body

    # Valid contract -> allow (silent)
    (repo / ".plumb" / "project.toml").write_text(COMPLETE_CONTRACT, encoding="utf-8")
    assert run_guard(repo, "--pre-edit", cfg=cfg, stdin=src_event)[:2] == (0, "")


@case("PreToolUse strict mode: ignores files outside any git repository and malformed stdin")
def _():
    non_git = ROOT / "outside"
    non_git.mkdir()
    cfg = make_cfg("contract.guard = strict\n")
    event = json.dumps({"tool_name": "Write", "tool_input": {"file_path": str(non_git / "notes.txt")}})
    assert run_guard(non_git, "--pre-edit", cfg=cfg, stdin=event)[:2] == (0, "")
    for bad in ("", "not json", "[]"):
        assert run_guard(non_git, "--pre-edit", cfg=cfg, stdin=bad)[:2] == (0, ""), bad


@case("--status reports default, config, and env override")
def _():
    repo = make_repo()
    _, out, _ = run_guard(repo, "--status")
    assert out.strip() == "advise (default)", out
    _, out, _ = run_guard(repo, "--status", cfg=make_cfg("contract.guard = strict\n"))
    assert out.strip() == "strict (contract.guard)", out
    _, out, _ = run_guard(repo, "--status", cfg=make_cfg("contract.guard = strict\n"), env={"PLUMB_CONTRACT_GUARD": "off"})
    assert out.strip() == "off (PLUMB_CONTRACT_GUARD)", out


@case("hooks.json wires contract-guard.py on SessionStart and PreToolUse:Edit|Write and never fails when missing")
def _():
    data = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    ss_cmds = [h["command"] for h in data["hooks"]["SessionStart"][0]["hooks"]]
    assert 'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/contract-guard.py" || true' in ss_cmds, ss_cmds
    pre_entries = {e.get("matcher"): e["hooks"] for e in data["hooks"]["PreToolUse"]}
    assert "Edit|Write" in pre_entries, pre_entries
    pre_cmd = pre_entries["Edit|Write"][0]["command"]
    assert pre_cmd == 'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/contract-guard.py" --pre-edit || true', pre_cmd
    missing = ROOT / "no-such-plugin"
    out = subprocess.run(["bash", "-c", pre_cmd.replace("${CLAUDE_PLUGIN_ROOT}", str(missing))],
                         input="{}", capture_output=True, text=True, timeout=30)
    assert (out.returncode, out.stdout) == (0, ""), (out.returncode, out.stdout, out.stderr)


shutil.rmtree(ROOT, ignore_errors=True)
if FAILED:
    print(f"\n{len(FAILED)} case(s) failed")
    sys.exit(1)
print("\nall cases ok")
