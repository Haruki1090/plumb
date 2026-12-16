#!/usr/bin/env python3
"""Fixture regression tests for the privacy-safe route audit.

    python3 -B scripts/test-route-audit.py

Synthetic Codex and Claude logs cover tool-id deduplication, structured launch/error/refusal
outcomes, worker and auxiliary exclusion, skill signals/declarations, judge-line conservatism,
privacy, the wrapper, and usage errors.  No real user transcript is read.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parent
SCRIPT = HERE / "route-audit.py"
WRAPPER = PLUGIN / "bin" / "plumb-route-audit"
TMP = Path(tempfile.mkdtemp(prefix="plumb-route-audit-test-"))
CODEX = TMP / "codex"
CLAUDE = TMP / "claude"
DAY = "2026-12-14T03:04:05.000Z"
PROMPT_SECRET = "PROMPT-PRIVATE-41d90"
PROSE_SECRET = "ASSISTANT-PRIVATE-b8a32"
RESULT_SECRET = "RESULT-PRIVATE-f7301"
PATH_SECRET = "PATH-PRIVATE-993c4"


def write(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records), encoding="utf-8")


def cmeta(sid: str, *, source="user", thread_source="user", ts: str = DAY) -> dict:
    return {"timestamp": ts, "type": "session_meta", "payload": {
        "type": "session_meta", "id": sid, "session_id": sid, "timestamp": ts,
        "source": source, "thread_source": thread_source,
    }}


def ccall(call_id: str, name: str, args, *, custom: bool = False) -> dict:
    payload = {"type": "custom_tool_call" if custom else "function_call", "id": "item-" + call_id,
               "call_id": call_id, "name": name, "status": "completed"}
    payload["input" if custom else "arguments"] = args if custom else json.dumps(args)
    return {"timestamp": DAY, "type": "response_item", "payload": payload}


def cout(call_id: str, output, *, custom: bool = False) -> dict:
    return {"timestamp": DAY, "type": "response_item", "payload": {
        "type": "custom_tool_call_output" if custom else "function_call_output",
        "id": "out-" + call_id, "call_id": call_id,
        "output": output if isinstance(output, str) else json.dumps(output),
    }}


def ctext(text: str) -> dict:
    return {"timestamp": DAY, "type": "response_item", "payload": {
        "type": "message", "role": "assistant", "content": [{"type": "output_text", "text": text}],
    }}


def lrec(kind: str, sid: str, *, content=None, sidechain: bool = False, **extra) -> dict:
    record = {"timestamp": DAY, "type": kind, "sessionId": sid, "isSidechain": sidechain}
    if content is not None:
        record["message"] = {"role": kind, "content": content}
    record.update(extra)
    return record


def ltool(call_id: str, name: str, inp: dict) -> dict:
    return {"type": "tool_use", "id": call_id, "name": name, "input": inp}


def lresult(sid: str, call_id: str, *, meta=None, is_error: bool = False, **extra) -> dict:
    return lrec("user", sid, content=[{"type": "tool_result", "tool_use_id": call_id,
                                      "is_error": is_error, "content": RESULT_SECRET}],
                toolUseResult=meta if meta is not None else RESULT_SECRET, **extra)


def run(*args: str, command=None) -> subprocess.CompletedProcess[str]:
    cmd = command or [sys.executable, "-B", str(SCRIPT)]
    return subprocess.run([*cmd, *args], text=True, capture_output=True)


try:
    # Codex owner: every native result, duplicate ids, one known plumb skill invocation/read,
    # and unstructured text that must not be promoted to a launch.
    c1 = [
        cmeta("codex-owner-" + PATH_SECRET),
        ccall("cw", "spawn_agent", {"agent_type": "plumb_worker", "task_name": "x", "message": PROMPT_SECRET}),
        ccall("cw", "spawn_agent", {"agent_type": "plumb_worker", "task_name": "x", "message": PROMPT_SECRET}),
        cout("cw", {"task_name": "/root/x"}),
        ccall("cf", "spawn_agent", {"agent_type": "plumb_judge", "task_name": "j", "message": PROMPT_SECRET}),
        cout("cf", {"status": "refused", "message": RESULT_SECRET}),
        ccall("ce", "spawn_agent", {"agent_type": "plumb_worker", "task_name": "e", "message": PROMPT_SECRET}),
        cout("ce", {"error": RESULT_SECRET}),
        ccall("cu", "spawn_agent", {"task_name": "u", "message": PROMPT_SECRET}),
        ccall("ct", "spawn_agent", {"agent_type": "client-secret-role", "task_name": "t", "message": PROMPT_SECRET}),
        cout("ct", "spawned successfully " + RESULT_SECRET),
        ccall("skill-one", "Skill", {"skill": "plumb:catch-up"}),
        ccall("read-one", "exec", "cat /cache/plumb/skills/catch-up/SKILL.md", custom=True),
        ccall("read-one", "exec", "cat /cache/plumb/skills/catch-up/SKILL.md", custom=True),
        ctext("skill: plumb:catch-up\njudge: skip: role.judge unset\n" + PROSE_SECRET),
    ]
    write(CODEX / "2026" / "12" / "14" / "owner.jsonl", c1)
    # A shorter relocated copy of the same session is ignored.
    # An archived transcript may predate its content on disk. Select by session start.
    os.utime(CODEX / "2026" / "12" / "14" / "owner.jsonl", (1, 1))
    write(CODEX / "copy" / "owner.jsonl", c1[:2])
    write(CODEX / "2026" / "12" / "14" / "cross.jsonl", [
        cmeta("codex-cross"), ctext("judge: cross-family review completed")])
    write(CODEX / "2026" / "12" / "14" / "negated-ja.jsonl", [
        cmeta("codex-negated-ja"), ctext("skill: plumb:catch-up\njudge: 別ファミリー未実施")])
    write(CODEX / "2026" / "12" / "14" / "negated-en.jsonl", [
        cmeta("codex-negated-en"), ctext("judge: no cross-family verification")])

    # A source object with a subagent key is a worker even without thread_source=subagent.
    write(CODEX / "2026" / "12" / "14" / "worker.jsonl", [
        cmeta("codex-worker", source={"subagent": {"parent": "x"}}),
        ccall("worker-attempt", "spawn_agent", {"agent_type": "worker", "task_name": "w", "message": PROMPT_SECRET}),
        cout("worker-attempt", {"task_name": "/root/w"}), ctext("judge: cross-family review completed")])
    # An exec-source primary is visible in scope but excluded from owner evidence.
    write(CODEX / "2026" / "12" / "14" / "exec.jsonl", [
        cmeta("codex-exec", source="exec"),
        ccall("exec-attempt", "spawn_agent", {"agent_type": "worker", "task_name": "w", "message": PROMPT_SECRET}),
        cout("exec-attempt", {"task_name": "/root/w"})])
    write(CODEX / "2026" / "12" / "13" / "old.jsonl", [
        cmeta("too-old", ts="2026-12-12T12:00:00Z"), ctext("judge: cross-family review completed")])
    (CODEX / "bad").mkdir(parents=True)
    (CODEX / "bad" / "no-timestamp.jsonl").write_text("not json\n", encoding="utf-8")

    # Claude owner: structured Agent results, duplicate tool id, Skill/Read signals, and a report line.
    sid = "claude-owner-" + PATH_SECRET
    claude_owner = [
        lrec("user", sid, content="ordinary owner request " + PROMPT_SECRET),
        lrec("assistant", sid, content=[
            {"type": "text", "text": "skill: plumb:catch-up\njudge: independent review reported\n" + PROSE_SECRET},
            ltool("la", "Agent", {"subagent_type": "implementer", "prompt": PROMPT_SECRET}),
            ltool("la", "Agent", {"subagent_type": "implementer", "prompt": PROMPT_SECRET}),
            ltool("lr", "Agent", {"subagent_type": "general-purpose", "prompt": PROMPT_SECRET}),
            ltool("le", "Agent", {"subagent_type": "web-fetch", "prompt": PROMPT_SECRET}),
            ltool("lu", "Agent", {"subagent_type": "implementer", "prompt": PROMPT_SECRET}),
            ltool("ls", "Skill", {"skill": "plumb:catch-up"}),
            ltool("lread", "Read", {"file_path": str(PLUGIN / "skills" / "catch-up" / "SKILL.md") + PATH_SECRET}),
        ]),
        lresult(sid, "la", meta={"status": "async_launched", "agentId": "agent-private"}),
        lresult(sid, "lr", meta={}, toolDenialKind="permission_denied"),
        lresult(sid, "le", meta={}, is_error=True),
    ]
    # Use a real SKILL.md boundary in a second Read call; the suffixed private path above is only a leak probe.
    claude_owner[1]["message"]["content"].append(
        ltool("lread2", "Read", {"file_path": str(PLUGIN / "skills" / "catch-up" / "SKILL.md")}))
    write(CLAUDE / "project" / "owner.jsonl", claude_owner)

    # Claude worker by nested path and by abbreviated .plumb/run brief path.
    write(CLAUDE / "project" / "parent" / "subagents" / "agent-x.jsonl", [
        lrec("assistant", "claude-parent", sidechain=True,
             content=[ltool("nested-agent", "Agent", {"subagent_type": "implementer", "prompt": PROMPT_SECRET})]),
        lresult("claude-parent", "nested-agent", meta={"status": "completed", "agentId": "nested"},
                isSidechain=True),
    ])
    write(CLAUDE / "project" / "brief-worker.jsonl", [
        lrec("user", "claude-brief", content="Read /repo/.plumb/run/native/release.md and follow it precisely."),
        lrec("assistant", "claude-brief", content=[
            ltool("brief-agent", "Agent", {"subagent_type": "implementer", "prompt": PROMPT_SECRET})]),
        lresult("claude-brief", "brief-agent", meta={"status": "completed", "agentId": "brief"}),
    ])

    base = ["--since", "2026-12-13", "--until", "2026-12-15",
            "--codex-dir", str(CODEX), "--claude-dir", str(CLAUDE)]
    got_json = run(*base, "--json")
    assert got_json.returncode == 0, got_json.stderr
    report = json.loads(got_json.stdout)
    assert report["schema"] == 1
    assert report["sessions"]["owner"] == {"total": 5, "codex": 4, "claude": 1}, report["sessions"]
    assert report["sessions"]["worker_excluded"] == {"total": 3, "codex": 1, "claude": 2}, report["sessions"]
    assert report["sessions"]["auxiliary_excluded"] == {"total": 1, "codex": 1, "claude": 0}, report["sessions"]
    assert report["native_agents"]["total"] == {
        "attempted": 9, "launched": 2, "refused": 2, "error": 2, "unknown": 3,
    }, report["native_agents"]
    roles = report["native_agents"]["by_role"]
    assert roles["plumb_worker"] == {"attempted": 2, "launched": 1, "refused": 0, "error": 1, "unknown": 0}
    assert roles["implementer"] == {"attempted": 2, "launched": 1, "refused": 0, "error": 0, "unknown": 1}
    assert roles["other"]["unknown"] == 1 and "client-secret-role" not in roles
    assert report["skills"]["signals"] == {"tool_invocations": 2, "read_signals": 2}, report["skills"]
    assert report["skills"]["sessions"] == {
        "with_signal": 2, "with_declaration": 3, "with_both": 2,
        "signal_without_declaration": 0, "declaration_without_signal": 1,
    }, report["skills"]
    assert report["skills"]["known_plumb_by_skill"] == {
        "plumb:catch-up": {"tool_invocations": 2, "read_signals": 2, "sessions_with_signal": 2}
    }, report["skills"]
    assert report["judge_lines"] == {
        "skip": 1, "reported": 3, "explicit_cross_family_reported": 1, "none": 0,
    }, report["judge_lines"]

    got_text = run(*base)
    assert got_text.returncode == 0, got_text.stderr
    assert "reports, not verification" in got_text.stdout
    assert "plumb:catch-up  2 / 2 / 2" in got_text.stdout
    for private in (PROMPT_SECRET, PROSE_SECRET, RESULT_SECRET, PATH_SECRET, "client-secret-role",
                    "codex-owner", "claude-owner", "agent-private", str(TMP)):
        assert private not in got_json.stdout and private not in got_text.stdout, private

    wrapper = run(*base, command=[str(WRAPPER)])
    assert wrapper.returncode == 0 and wrapper.stdout == got_text.stdout, wrapper.stderr
    assert os.access(WRAPPER, os.X_OK)

    # One runtime may be absent. Both absent is a privacy-safe usage error and prints no path.
    empty = TMP / "empty-codex"
    empty.mkdir()
    one = run("--since", "2026-12-13", "--until", "2026-12-15", "--codex-dir", str(empty),
              "--claude-dir", str(TMP / PATH_SECRET), "--json")
    assert one.returncode == 0 and json.loads(one.stdout)["sources_available"] == {"codex": True, "claude": False}
    missing = run("--since", "2026-12-13", "--codex-dir", str(TMP / PATH_SECRET),
                  "--claude-dir", str(TMP / (PATH_SECRET + "-2")))
    assert missing.returncode == 2 and PATH_SECRET not in missing.stderr
    for bad in ([], ["--since", "bad"], ["--since", "2026-12-15", "--until", "2026-12-13"]):
        assert run(*bad).returncode == 2, bad
    assert run("--help").returncode == 0
    assert not list((HERE / "__pycache__").glob("route-audit*.pyc")), "route-audit wrote bytecode"
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("ok")
