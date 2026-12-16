#!/usr/bin/env python3
"""Privacy-safe local audit of native agent, skill, and judge routing signals.

Reads Codex ``~/.codex/sessions`` and Claude ``~/.claude/projects`` JSONL files.  The
report contains aggregate counts and role metadata only: never session/tool ids, paths,
prompts, assistant prose, tool arguments, or tool results.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable, Iterator, Optional


SCHEMA = 1
ROOT = Path(__file__).resolve().parent.parent
AGENT_TOOLS = {"Agent", "Task"}
LAUNCHED = {"async_launched", "completed", "launched", "running", "success", "succeeded"}
REFUSED = {"denied", "refused", "rejected", "permission_denied"}
ERRORED = {"error", "failed", "failure", "invalid"}
OUTCOMES = ("launched", "refused", "error", "unknown")
ROLE_SAFE = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")
SKILL_FILE = re.compile(r"(?:^|[/\\])SKILL\.md(?:$|[^A-Za-z0-9_.-])", re.I)
SKILL_LINE = re.compile(
    r"^(?:[\s>*`+\-#]|\d+[.)])*(?:skill|skills)(?:\*\*|\*|`)*\s*:\s*(\S.*)$",
    re.I,
)
JUDGE_LINE = re.compile(
    r"^(?:[\s>*`+\-#]|\d+[.)])*judge(?:\*\*|\*|`)*\s*:\s*(.*)$",
    re.I,
)
CROSS_FAMILY = re.compile(
    r"\b(?:cross[- ]family|different[- ](?:model )?family)\b|(?:別|異なる)[^\n]{0,12}ファミリ",
    re.I,
)
NEGATED_CROSS_FAMILY = re.compile(
    r"\b(?:no|not|without)\b[^\n]{0,28}\b(?:cross[- ]family|different[- ](?:model )?family)\b"
    r"|\b(?:cross[- ]family|different[- ](?:model )?family)\b[^\n]{0,28}"
    r"\b(?:not|without|unverified|not[_ -]done|not[_ -]performed)\b"
    r"|(?:別|異なる)[^\n]{0,12}ファミリ[^\n]{0,16}(?:未実施|なし|無し|していない|できず|せず)"
    r"|(?:未実施|なし|無し)[^\n]{0,16}(?:別|異なる)[^\n]{0,12}ファミリ",
    re.I,
)


def known_plumb_skills() -> set[str]:
    names = {"plumb"}
    skills = ROOT / "skills"
    if skills.is_dir():
        names.update(f"plumb:{path.parent.name}" for path in skills.glob("*/SKILL.md"))
    return names


KNOWN_PLUMB_SKILLS = known_plumb_skills()
KNOWN_ROLES = {
    "default", "general-purpose", "Explore", "Plan", "explorer", "implementer", "worker", "web-fetch",
}
KNOWN_ROLES.update(path.stem.replace("-", "_") for path in (ROOT / ".codex" / "agents").glob("*.toml"))
WORKER_BRIEF_PATH = re.compile(r"(?:^|[\s'\"`(])\S*\.plumb/run/\S*\.md(?:$|[\s'\"`)])", re.I)


@dataclass
class Attempt:
    tool_id: str
    role: str
    outcome: str


@dataclass
class Session:
    runtime: str
    key: str
    record_count: int
    worker: bool
    auxiliary: bool = False
    attempts: list[Attempt] = field(default_factory=list)
    skill_tool_ids: set[str] = field(default_factory=set)
    skill_read_ids: set[str] = field(default_factory=set)
    plumb_skill_tools: dict[str, set[str]] = field(default_factory=dict)
    plumb_skill_reads: dict[str, set[str]] = field(default_factory=dict)
    skill_declared: bool = False
    judge: str = "none"

    def preference(self) -> tuple[int, int, int]:
        """Choose the most complete copy when a session exists in several directories."""
        signals = len(self.attempts) + len(self.skill_tool_ids) + len(self.skill_read_ids)
        return self.record_count, signals, int(self.skill_declared or self.judge != "none")


def local_day(value: Any) -> Optional[date]:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
        return parsed.astimezone().date()
    except (ValueError, OverflowError):
        return None


def json_object(value: Any) -> Optional[dict[str, Any]]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            decoded = json.loads(value)
        except (json.JSONDecodeError, ValueError, TypeError):
            return None
        return decoded if isinstance(decoded, dict) else None
    return None


def tool_input(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, ValueError, TypeError):
            return value
    return value


def safe_role(value: Any, default: str) -> str:
    role = str(value or default).strip()
    return role if ROLE_SAFE.fullmatch(role) and role in KNOWN_ROLES else "other"


def compact_status(value: Any) -> str:
    return str(value or "").strip().lower().replace("-", "_").replace(" ", "_")


def structured_flag(obj: dict[str, Any], names: Iterable[str]) -> bool:
    for name in names:
        value = obj.get(name)
        if value is True:
            return True
        if isinstance(value, str) and value.strip().lower() in {"true", "yes", "1"}:
            return True
    return False


def codex_outcome(output: Any) -> str:
    obj = json_object(output)
    if obj is None:
        return "unknown"
    status = compact_status(obj.get("status") or obj.get("outcome"))
    if status in REFUSED or structured_flag(obj, ("refused", "denied", "rejected")):
        return "refused"
    if status in ERRORED or structured_flag(obj, ("is_error", "isError")) or obj.get("error"):
        return "error"
    if status in LAUNCHED or obj.get("task_name") or obj.get("agent_id"):
        return "launched"
    return "unknown"


def claude_outcome(result: Optional[dict[str, Any]]) -> str:
    if result is None:
        return "unknown"
    denial = compact_status(result.get("denial"))
    decision = compact_status(result.get("decision"))
    meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
    status = compact_status(meta.get("status"))
    if denial not in {"", "none", "allow", "allowed"} or decision in REFUSED or status in REFUSED:
        return "refused"
    if bool(result.get("is_error")) or status in ERRORED:
        return "error"
    if status in LAUNCHED and (meta.get("agentId") or meta.get("agent_id")):
        return "launched"
    if meta.get("agentId") or meta.get("agent_id"):
        return "launched"
    return "unknown"


def merge_outcome(old: str, new: str) -> str:
    if old == new:
        return old
    if old == "unknown":
        return new
    if new == "unknown":
        return old
    # Conflicting structured observations must not be resolved by optimistic precedence.
    return "unknown"


def merge_attempt(old: Attempt, new: Attempt) -> Attempt:
    role = old.role if old.role == new.role else "other"
    return Attempt(old.tool_id, role, merge_outcome(old.outcome, new.outcome))


def unfenced_lines(texts: Iterable[str]) -> Iterator[str]:
    fenced = False
    for text in texts:
        for line in text.splitlines():
            if line.lstrip().startswith(("```", "~~~")):
                fenced = not fenced
                continue
            if not fenced:
                yield line


def declarations(texts: Iterable[str]) -> tuple[bool, str]:
    skill = False
    judge = "none"
    for line in unfenced_lines(texts):
        sm = SKILL_LINE.match(line)
        if sm and sm.group(1).strip() and not sm.group(1).lstrip().startswith("<"):
            skill = True
        jm = JUDGE_LINE.match(line)
        if not jm:
            continue
        value = jm.group(1).strip().strip("*` ")
        if not value or value.startswith("<"):
            continue
        if value.lower().startswith("skip"):
            if value[4:].lstrip(" :").strip():
                judge = "skip"
        elif CROSS_FAMILY.search(value) and not NEGATED_CROSS_FAMILY.search(value):
            judge = "explicit_cross_family_reported"
        else:
            judge = "reported"
    return skill, judge


def message_texts(content: Any) -> Iterator[str]:
    if isinstance(content, str):
        yield content
    elif isinstance(content, list):
        for block in content:
            if isinstance(block, str):
                yield block
            elif isinstance(block, dict) and block.get("type") in {"text", "output_text"}:
                text = block.get("text")
                if isinstance(text, str):
                    yield text


def input_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    except (TypeError, ValueError):
        return ""


def is_skill_invocation(name: Any) -> bool:
    lowered = str(name or "").lower()
    return lowered == "skill" or lowered.endswith("skills.read") or lowered.endswith("skills__read")


def is_skill_read(name: Any, inp: Any) -> bool:
    lowered = str(name or "").lower()
    readish = any(word in lowered for word in ("read", "exec", "bash", "shell", "command", "js"))
    return readish and bool(SKILL_FILE.search(input_text(inp)))


def plumb_invocation(name: Any, inp: Any) -> Optional[str]:
    if not is_skill_invocation(name) or not isinstance(inp, dict):
        return None
    candidate = str(inp.get("skill") or inp.get("name") or "").strip()
    return candidate if candidate in KNOWN_PLUMB_SKILLS else None


def plumb_reads(name: Any, inp: Any) -> set[str]:
    if not is_skill_read(name, inp):
        return set()
    raw = input_text(inp).replace("\\/", "/")
    found = set()
    for skill in KNOWN_PLUMB_SKILLS:
        if skill == "plumb":
            continue
        leaf = re.escape(skill.split(":", 1)[1])
        if re.search(r"(?:^|[/\\])skills[/\\]" + leaf + r"[/\\]SKILL\.md(?:$|[^A-Za-z0-9_.-])", raw, re.I):
            found.add(skill)
    root_path = re.escape(str(ROOT / "SKILL.md"))
    cached_root = r"plugins[/\\]cache[/\\]plumb[/\\]plumb[/\\][^/\\\s\"']+[/\\]SKILL\.md"
    if re.search(root_path, raw) or re.search(cached_root, raw, re.I):
        found.add("plumb")
    return found


def read_records(path: Path, since: date, until: date) -> tuple[Optional[date], list[dict[str, Any]]]:
    day = None
    records: list[dict[str, Any]] = []
    with path.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                item = json.loads(line)
            except (json.JSONDecodeError, ValueError):
                continue
            if isinstance(item, dict):
                if day is None:
                    day = first_day([item])
                    if day is not None and not since <= day <= until:
                        return day, []
                records.append(item)
    return day, records


def first_day(records: list[dict[str, Any]]) -> Optional[date]:
    for record in records:
        day = local_day(record.get("timestamp"))
        if day is not None:
            return day
        payload = record.get("payload")
        if isinstance(payload, dict):
            day = local_day(payload.get("timestamp"))
            if day is not None:
                return day
    return None


def codex_session(path: Path, records: list[dict[str, Any]]) -> Session:
    meta = next(
        (r.get("payload") for r in records if r.get("type") == "session_meta" and isinstance(r.get("payload"), dict)),
        {},
    )
    sid = str(meta.get("id") or meta.get("session_id") or path.stem)
    worker = meta.get("thread_source") == "subagent"
    source = meta.get("source")
    if isinstance(source, dict) and "subagent" in source:
        worker = True
    auxiliary = source == "exec" or (isinstance(source, dict) and "exec" in source)

    outputs: dict[str, Any] = {}
    calls: list[tuple[str, str, Any]] = []
    texts: list[str] = []
    skill_tools: set[str] = set()
    skill_reads: set[str] = set()
    plumb_tools: dict[str, set[str]] = {}
    plumb_read_signals: dict[str, set[str]] = {}
    for index, record in enumerate(records):
        if record.get("type") != "response_item" or not isinstance(record.get("payload"), dict):
            continue
        payload = record["payload"]
        kind = payload.get("type")
        if kind in {"function_call_output", "custom_tool_call_output"}:
            call_id = str(payload.get("call_id") or payload.get("id") or "")
            if call_id:
                outputs[call_id] = payload.get("output")
            continue
        if kind == "message" and payload.get("role") == "assistant":
            texts.extend(message_texts(payload.get("content")))
            continue
        if kind not in {"function_call", "custom_tool_call"}:
            continue
        name = str(payload.get("name") or "")
        call_id = str(payload.get("call_id") or payload.get("id") or f"missing:{index}")
        inp = tool_input(payload.get("arguments") if kind == "function_call" else payload.get("input"))
        if name == "spawn_agent":
            calls.append((call_id, name, inp))
        if is_skill_invocation(name):
            skill_tools.add(call_id)
            skill = plumb_invocation(name, inp)
            if skill:
                plumb_tools.setdefault(skill, set()).add(call_id)
        if is_skill_read(name, inp):
            skill_reads.add(call_id)
            for skill in plumb_reads(name, inp):
                plumb_read_signals.setdefault(skill, set()).add(call_id)

    attempts: dict[str, Attempt] = {}
    for call_id, _, inp in calls:
        args = inp if isinstance(inp, dict) else {}
        role = safe_role(args.get("agent_type"), "default")
        attempt = Attempt(call_id, role, codex_outcome(outputs.get(call_id)))
        attempts[call_id] = merge_attempt(attempts[call_id], attempt) if call_id in attempts else attempt
    skill_declared, judge = declarations(texts)
    return Session(runtime="codex", key=sid, record_count=len(records), worker=worker, auxiliary=auxiliary,
                   attempts=list(attempts.values()), skill_tool_ids=skill_tools, skill_read_ids=skill_reads,
                   plumb_skill_tools=plumb_tools, plumb_skill_reads=plumb_read_signals,
                   skill_declared=skill_declared, judge=judge)


def claude_text_blocks(record: dict[str, Any]) -> Iterator[str]:
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        yield content
    elif isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
                yield block["text"]


def first_human_text(records: list[dict[str, Any]]) -> str:
    for record in records:
        if record.get("type") != "user" or record.get("isSidechain"):
            continue
        parts = list(claude_text_blocks(record))
        if parts:
            text = "\n".join(parts).strip()
            if text and not text.startswith("<"):
                return text
    return ""


def claude_is_worker(path: Path, records: list[dict[str, Any]]) -> bool:
    if "subagents" in path.parts:
        return True
    conversational = [r for r in records if r.get("type") in {"assistant", "user"}]
    if conversational and all(bool(r.get("isSidechain")) for r in conversational):
        return True
    first = first_human_text(records)
    first_line = (first.splitlines() or [""])[0]
    return ("worker-rules.md" in first_line or first_line.lstrip().startswith("# Lane ")
            or bool(WORKER_BRIEF_PATH.search(first_line)))


def claude_session(path: Path, records: list[dict[str, Any]]) -> Session:
    worker = claude_is_worker(path, records)
    sid = next((str(r.get("sessionId")) for r in records if r.get("sessionId")), path.stem)
    agent_id = next((str(r.get("agentId")) for r in records if r.get("agentId")), "")
    key = sid + (":" + (agent_id or path.stem) if worker else "")
    results: dict[str, dict[str, Any]] = {}
    texts: list[str] = []
    tool_calls: list[tuple[str, str, Any]] = []
    skill_tools: set[str] = set()
    skill_reads: set[str] = set()
    plumb_tools: dict[str, set[str]] = {}
    plumb_read_signals: dict[str, set[str]] = {}

    for record in records:
        if not worker and record.get("isSidechain"):
            continue
        kind = record.get("type")
        message = record.get("message") if isinstance(record.get("message"), dict) else {}
        content = message.get("content")
        if kind == "assistant":
            texts.extend(claude_text_blocks(record))
            for block in content if isinstance(content, list) else []:
                if not isinstance(block, dict) or block.get("type") != "tool_use":
                    continue
                name = str(block.get("name") or "")
                call_id = str(block.get("id") or f"missing:{len(tool_calls)}")
                inp = block.get("input") if isinstance(block.get("input"), dict) else {}
                tool_calls.append((call_id, name, inp))
                if is_skill_invocation(name):
                    skill_tools.add(call_id)
                    skill = plumb_invocation(name, inp)
                    if skill:
                        plumb_tools.setdefault(skill, set()).add(call_id)
                if is_skill_read(name, inp):
                    skill_reads.add(call_id)
                    for skill in plumb_reads(name, inp):
                        plumb_read_signals.setdefault(skill, set()).add(call_id)
        elif kind == "user":
            for block in content if isinstance(content, list) else []:
                if not isinstance(block, dict) or block.get("type") != "tool_result":
                    continue
                call_id = str(block.get("tool_use_id") or "")
                if not call_id:
                    continue
                permission = record.get("permissionDecision")
                if isinstance(permission, dict):
                    permission = permission.get("decision") or permission.get("behavior")
                results[call_id] = {
                    "is_error": bool(block.get("is_error")),
                    "denial": record.get("toolDenialKind"),
                    "decision": permission,
                    "meta": record.get("toolUseResult") if isinstance(record.get("toolUseResult"), dict) else {},
                }

    attempts: dict[str, Attempt] = {}
    for call_id, name, inp in tool_calls:
        if name not in AGENT_TOOLS:
            continue
        role = safe_role(inp.get("subagent_type") or inp.get("agent_type"), "general-purpose")
        attempt = Attempt(call_id, role, claude_outcome(results.get(call_id)))
        attempts[call_id] = merge_attempt(attempts[call_id], attempt) if call_id in attempts else attempt
    skill_declared, judge = declarations(texts)
    return Session(runtime="claude", key=key, record_count=len(records), worker=worker,
                   attempts=list(attempts.values()), skill_tool_ids=skill_tools, skill_read_ids=skill_reads,
                   plumb_skill_tools=plumb_tools, plumb_skill_reads=plumb_read_signals,
                   skill_declared=skill_declared, judge=judge)


def candidates(roots: list[Path]) -> Iterator[Path]:
    seen: set[str] = set()
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.rglob("*.jsonl"):
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                resolved = os.path.realpath(path)
            except OSError:
                continue
            if resolved not in seen:
                seen.add(resolved)
                yield path


def collect(runtime: str, roots: list[Path], since: date, until: date) -> tuple[list[Session], Counter[str]]:
    best: dict[str, Session] = {}
    excluded: Counter[str] = Counter()
    for path in candidates(roots):
        try:
            day, records = read_records(path, since, until)
        except OSError:
            excluded["unreadable"] += 1
            continue
        if day is None:
            excluded["no_timestamp"] += 1
            continue
        if not since <= day <= until:
            continue
        session = codex_session(path, records) if runtime == "codex" else claude_session(path, records)
        if session.key not in best or session.preference() > best[session.key].preference():
            best[session.key] = session
    return list(best.values()), excluded


def aggregate(sessions: list[Session], availability: dict[str, bool], excluded: Counter[str],
              since: date, until: date) -> dict[str, Any]:
    owners = [s for s in sessions if not s.worker and not s.auxiliary]
    workers = [s for s in sessions if s.worker]
    auxiliary = [s for s in sessions if not s.worker and s.auxiliary]
    owner_by_runtime = Counter(s.runtime for s in owners)
    worker_by_runtime = Counter(s.runtime for s in workers)
    auxiliary_by_runtime = Counter(s.runtime for s in auxiliary)

    attempts: dict[tuple[str, str], Attempt] = {}
    for session in owners:
        for attempt in session.attempts:
            key = session.runtime, attempt.tool_id
            attempts[key] = merge_attempt(attempts[key], attempt) if key in attempts else attempt
    by_role: dict[str, Counter[str]] = {}
    for attempt in attempts.values():
        by_role.setdefault(attempt.role, Counter())[attempt.outcome] += 1
    agent_roles: dict[str, dict[str, int]] = {}
    total = Counter()
    for role in sorted(by_role):
        counts = by_role[role]
        row = {outcome: counts[outcome] for outcome in OUTCOMES}
        row["attempted"] = sum(row.values())
        agent_roles[role] = {"attempted": row.pop("attempted"), **row}
        total.update(counts)
    agent_total = {outcome: total[outcome] for outcome in OUTCOMES}
    agent_total = {"attempted": sum(agent_total.values()), **agent_total}

    tool_signal_ids = {(s.runtime, i) for s in owners for i in s.skill_tool_ids}
    read_signal_ids = {(s.runtime, i) for s in owners for i in s.skill_read_ids}
    plumb_by_skill: dict[str, dict[str, int]] = {}
    for skill in sorted(KNOWN_PLUMB_SKILLS):
        tool_ids = {(s.runtime, tool_id) for s in owners for tool_id in s.plumb_skill_tools.get(skill, set())}
        read_ids = {(s.runtime, tool_id) for s in owners for tool_id in s.plumb_skill_reads.get(skill, set())}
        skill_sessions = sum(bool(s.plumb_skill_tools.get(skill) or s.plumb_skill_reads.get(skill)) for s in owners)
        if tool_ids or read_ids:
            plumb_by_skill[skill] = {
                "tool_invocations": len(tool_ids),
                "read_signals": len(read_ids),
                "sessions_with_signal": skill_sessions,
            }
    signal_sessions = sum(bool(s.skill_tool_ids or s.skill_read_ids) for s in owners)
    declared_sessions = sum(s.skill_declared for s in owners)
    both_sessions = sum(bool(s.skill_tool_ids or s.skill_read_ids) and s.skill_declared for s in owners)

    judge = Counter(s.judge for s in owners)
    limitations = [
        "Sessions are selected by the local date of their first timestamp; --until is inclusive.",
        "Worker/subagent and Codex exec-source sessions are counted separately and excluded from agent, skill, and judge summaries.",
        "Launch means structured tool output reported an agent/task id; unstructured result text never proves launch.",
        "Arbitrary custom role names are grouped as other; only the runtime's known role allowlist is emitted.",
        "Claude worker briefs are recognized from sidechain/subagents metadata or a worker-rules, Lane, or .plumb/run Markdown marker.",
        "Skill reads are tool-input signals, not proof that the complete instruction file was followed.",
        "Judge categories come only from explicit assistant judge: lines. Cross-family execution and independence are not verified.",
        "No session ids, tool ids, paths, prompts, assistant prose, tool arguments, or tool results are emitted.",
    ]
    return {
        "schema": SCHEMA,
        "since": since.isoformat(),
        "until": until.isoformat(),
        "sources_available": {name: bool(availability.get(name)) for name in ("codex", "claude")},
        "sessions": {
            "owner": {"total": len(owners), "codex": owner_by_runtime["codex"], "claude": owner_by_runtime["claude"]},
            "worker_excluded": {"total": len(workers), "codex": worker_by_runtime["codex"], "claude": worker_by_runtime["claude"]},
            "auxiliary_excluded": {"total": len(auxiliary), "codex": auxiliary_by_runtime["codex"], "claude": auxiliary_by_runtime["claude"]},
            "excluded_files": {key: excluded[key] for key in ("unreadable", "no_timestamp")},
        },
        "native_agents": {"total": agent_total, "by_role": agent_roles},
        "skills": {
            "signals": {"tool_invocations": len(tool_signal_ids), "read_signals": len(read_signal_ids)},
            "known_plumb_by_skill": plumb_by_skill,
            "sessions": {
                "with_signal": signal_sessions,
                "with_declaration": declared_sessions,
                "with_both": both_sessions,
                "signal_without_declaration": signal_sessions - both_sessions,
                "declaration_without_signal": declared_sessions - both_sessions,
            },
        },
        "judge_lines": {
            "skip": judge["skip"],
            "reported": judge["reported"],
            "explicit_cross_family_reported": judge["explicit_cross_family_reported"],
            "none": judge["none"],
        },
        "limitations": limitations,
    }


def render(report: dict[str, Any]) -> str:
    sessions = report["sessions"]
    agents = report["native_agents"]
    skills = report["skills"]
    judge = report["judge_lines"]
    out = [
        f"plumb route audit {report['since']} to {report['until']} (local session-start dates)",
        "",
        "sessions",
        f"  owner             {sessions['owner']['total']} (codex {sessions['owner']['codex']}, claude {sessions['owner']['claude']})",
        f"  worker, excluded  {sessions['worker_excluded']['total']} (codex {sessions['worker_excluded']['codex']}, claude {sessions['worker_excluded']['claude']})",
        f"  auxiliary, excluded  {sessions['auxiliary_excluded']['total']} (codex {sessions['auxiliary_excluded']['codex']}, claude {sessions['auxiliary_excluded']['claude']})",
        "",
        "native agent attempts (owner sessions only; tool ids deduplicated)",
        "  role  attempted  launched  refused  error  unknown",
    ]
    for role, row in agents["by_role"].items():
        out.append(f"  {role}  {row['attempted']}  {row['launched']}  {row['refused']}  {row['error']}  {row['unknown']}")
    row = agents["total"]
    out.append(f"  all  {row['attempted']}  {row['launched']}  {row['refused']}  {row['error']}  {row['unknown']}")
    out += [
        "",
        "skill signals and declarations (owner sessions only)",
        f"  tool invocations          {skills['signals']['tool_invocations']}",
        f"  SKILL.md read signals     {skills['signals']['read_signals']}",
        f"  sessions with signal      {skills['sessions']['with_signal']}",
        f"  sessions with declaration {skills['sessions']['with_declaration']}",
        f"  both                       {skills['sessions']['with_both']}",
        f"  signal only                {skills['sessions']['signal_without_declaration']}",
        f"  declaration only           {skills['sessions']['declaration_without_signal']}",
    ]
    if skills["known_plumb_by_skill"]:
        out.append("  known plumb skills (tool / read / sessions)")
        for name, counts in skills["known_plumb_by_skill"].items():
            out.append(f"    {name}  {counts['tool_invocations']} / {counts['read_signals']} / {counts['sessions_with_signal']}")
    out += [
        "",
        "judge: lines (owner sessions only; reports, not verification)",
        f"  skip                              {judge['skip']}",
        f"  reported                          {judge['reported']}",
        f"  explicitly cross-family reported  {judge['explicit_cross_family_reported']}",
        f"  none                              {judge['none']}",
        "",
        "limitations",
    ]
    out.extend("  - " + item for item in report["limitations"])
    excluded = sessions["excluded_files"]
    if excluded["unreadable"] or excluded["no_timestamp"]:
        out.append(f"  - Excluded files: unreadable {excluded['unreadable']}, no timestamp {excluded['no_timestamp']}.")
    return "\n".join(out)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="plumb-route-audit",
        description="Aggregate privacy-safe routing signals from local Codex and Claude JSONL sessions.",
    )
    parser.add_argument("--since", required=True, type=date.fromisoformat,
                        help="first local session-start date, YYYY-MM-DD")
    parser.add_argument("--until", type=date.fromisoformat, default=None,
                        help="last local session-start date, inclusive (default: today)")
    parser.add_argument("--codex-dir", action="append", default=None,
                        help="Codex sessions root (default: ~/.codex/sessions; repeatable)")
    parser.add_argument("--claude-dir", action="append", default=None,
                        help="Claude projects root (default: ~/.claude/projects; repeatable)")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of the text report")
    args = parser.parse_args(argv)
    until = args.until or date.today()
    if until < args.since:
        parser.error("--until is before --since")

    codex_roots = [Path(os.path.expanduser(p)) for p in (args.codex_dir or ["~/.codex/sessions"])]
    claude_roots = [Path(os.path.expanduser(p)) for p in (args.claude_dir or ["~/.claude/projects"])]
    availability = {
        "codex": any(path.is_dir() for path in codex_roots),
        "claude": any(path.is_dir() for path in claude_roots),
    }
    if not any(availability.values()):
        print("plumb-route-audit: no local transcript directory found", file=sys.stderr)
        return 2

    codex, codex_excluded = collect("codex", codex_roots, args.since, until)
    claude, claude_excluded = collect("claude", claude_roots, args.since, until)
    excluded = codex_excluded + claude_excluded
    report = aggregate(codex + claude, availability, excluded, args.since, until)
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else render(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
