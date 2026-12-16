#!/usr/bin/env python3
"""Did plumb's entry fire in real sessions? Read Claude Code transcripts on this machine and count it.

process-eval measures the entry on fixed prompts in a fixture repository. This reads the owner's own
sessions: the `playbook: <file>` or `playbook: skip: <reason>` line each session wrote, and whether the
playbook it named was opened in the same session, and whether a session that changed files or delegated
wrote a `judge:` line. Nothing is judged about whether the named playbook was the right one or the judge
line says anything true.

Read-only, no network, nothing written. Prints counts, playbook file names, plumb versions and session
ids; never prompt text, assistant text (a judge line's text included), file contents or paths outside the
plugin. The line regexes and the rules for what counts as opening plumb are process-eval.py's, imported,
not copied.
"""
import argparse, glob, json, os, re, runpy, shlex, sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
pe = runpy.run_path(str(ROOT / "scripts" / "process-eval.py"))
PLAYBOOK_LINE, JUDGE_LINE, line_value, opened_by, load_cases = pe["PLAYBOOK_LINE"], pe["JUDGE_LINE"], pe["line_value"], pe["opened_by"], pe["load_cases"]

CHANGE_TOOLS = ("Edit", "Write", "NotebookEdit")
DELEGATE_TOOLS = ("Agent", "Task")
# The card's first line, at the start of a line of the SessionStart hook's output: `plumb session card (plumb X.Y.Z;`.
CARD_LINE = re.compile(r"^plumb session card \(plumb ([^;\n]*);", re.M)
VERSION = re.compile(r"\d+\.\d+\.\d+")
# Any path under .../plugins/cache/plumb/plumb/<version>/ that a tool call names.
CACHE_DIR = re.compile(r"(?:~|/)[^\s'\"`;|&()<>\\]*?/plugins/cache/plumb/plumb/([^/\s'\"`;|&()<>\\]+)")
SEGMENT = re.compile(r"&&|\|\||[;|\n]")
GIT_VALUE_OPTIONS = ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path")
SKIP = re.compile(r"skip\s*:", re.I)
FIRST_WORD_EDGES = "`*_'\"()[]<>{},.;:"
SKILL_NAME = re.compile(r"plumb:[A-Za-z0-9\-]+$")
LANE_BRIEF = re.compile(
    r"(?:^|[\s'\"`(])(?:\S*brief[^/\s'\"`)]*\.md|\S*\.plumb/run/\S*(?:brief|lane)\S*\.md)(?![A-Za-z0-9._/-])",
    re.I,
)
OTHER = "(not a plumb playbook)"
UNKNOWN = "unknown"

ROWS = (
    ("sessions", "sessions in the period"),
    ("card", "with the card"),
    ("named", "named a playbook"),
    ("named_opened", "named and opened it"),
    ("named_not_opened", "named, not opened"),
    ("skipped", "skipped"),
    ("skipped_changed", "skipped, then changed files or delegated"),
    ("no_line", "no line"),
    ("changed", "changed files or delegated"),
    ("judge", "  with a judge line"),
    ("work_turns", "turns that changed files or delegated"),
    ("work_turns_line", "  with a playbook line"),
)


def clean(text, keep):
    return re.sub(r"[^" + keep + "]", "", str(text))[:80]


def local_date(ts):
    if not isinstance(ts, str):
        return None
    try:
        return datetime.fromisoformat(ts[:-1] + "+00:00" if ts.endswith("Z") else ts).astimezone().date()
    except ValueError:
        return None


def human_text(d):
    """The text of a user record a person typed (not a tool result, not injected `<...>` context), else None."""
    if d.get("type") != "user":
        return None
    content = (d.get("message") or {}).get("content")
    if isinstance(content, str):
        parts = [content]
    elif isinstance(content, list):
        parts = [b.get("text") or "" for b in content if isinstance(b, dict) and b.get("type") == "text"]
    else:
        return None
    text = "\n".join(parts).strip()
    return text if text and not text.startswith("<") else None


def strings(value):
    """Every string inside a JSON value."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)


def hook_card(d):
    """(is the card, its version or None) for a record. The card is the SessionStart hook's output: a hook
    attachment or a system record. A person's message, a file read or a tool result that quotes the line is not it."""
    kind = d.get("type")
    if kind == "attachment":
        a = d.get("attachment")
        if not isinstance(a, dict) or not str(a.get("type") or "").startswith("hook_") or a.get("hookEvent") != "SessionStart":
            return False, None
        source = [v for k, v in a.items() if k != "command"]
    elif kind == "system" and d.get("subtype") == "hook_response":
        source = [v for k, v in d.items() if k != "command"]
    else:
        return False, None
    texts = []
    for text in strings(source):
        texts.append(text)
        # The hook's stdout is JSON: {"hookSpecificOutput": {"additionalContext": "plumb session card ..."}}.
        try:
            texts.extend(strings(json.loads(text)))
        except (ValueError, TypeError):
            pass
    for text in texts:
        m = CARD_LINE.search(text)
        if m:
            return True, m.group(1).strip() if VERSION.fullmatch(m.group(1).strip()) else None
    return False, None


def git_commits(command):
    """Whether a Bash command runs `git commit` as a command (not a word of another command, not --dry-run)."""
    for seg in SEGMENT.split(command):
        try:
            words = shlex.split(seg)
        except ValueError:
            words = seg.split()
        words = [w.strip("(){}") for w in words]
        words = [w for w in words if w]
        while words and (re.fullmatch(r"[A-Za-z_]\w*=\S*", words[0]) or words[0] in ("sudo", "env", "command")):
            words.pop(0)
        if not words or words[0] != "git":
            continue
        i = 1
        while i < len(words) and words[i].startswith("-"):
            i += 2 if words[i] in GIT_VALUE_OPTIONS else 1
        if i < len(words) and words[i] == "commit" and "--dry-run" not in words[i + 1:]:
            return True
    return False


def unfenced_lines(texts):
    """The lines of the assistant text outside fenced code blocks: a judge line shown as a format is not one."""
    for text in texts:
        fenced = False
        for line in text.splitlines():
            if line.lstrip().startswith(("```", "~~~")):
                fenced = not fenced
                continue
            if not fenced:
                yield line


def judge_ok(value):
    """A judge line names a result, or `skip:` with a reason; a bare `judge:` or `judge: skip:` is neither."""
    if not value or value.startswith("<"):
        return False
    if value.lower().startswith("skip"):
        return bool(value[4:].lstrip(" :").strip())
    return True


def first_word(value):
    # `fixing-a-bug.md（原因）` and `fixing-a-bug.md。` name fixing-a-bug.md: a .md name ends the word.
    m = re.match(r"[`*_'\"(\[<{]*([\w./-]+?\.md)(?![\w.-])", value.strip())
    return m.group(1) if m else (value.split() or [""])[0].strip(FIRST_WORD_EDGES)


RUN_INSTRUCTION = re.compile(
    r"^Read [^\n]*?\.plumb/run/[^\n]+\.md and follow it precisely[.]?$", re.I)


def is_lane(first_human):
    first = (first_human.splitlines() or [""])[0]
    return ("worker-rules.md" in first or first.lstrip().startswith("# Lane ")
            or bool(LANE_BRIEF.search(first_human)) or bool(RUN_INSTRUCTION.fullmatch(first.strip())))


def read_session(path, since, until, eval_prompts):
    """One transcript in, one row out; or (None, reason) when it is not a session of the period."""
    records = 0
    first, cwd = None, "/"
    calls, texts, turns, first_human, card, version = [], [], [], None, False, None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                d = json.loads(line)
            except (json.JSONDecodeError, ValueError):
                continue
            if not isinstance(d, dict):
                continue
            records += 1
            if first is None:
                day = local_date(d.get("timestamp"))
                if day is not None:
                    first = day
                    if not since <= first <= until:
                        return None, "period"
            if d.get("isSidechain"):
                continue
            if isinstance(d.get("cwd"), str):
                cwd = d["cwd"]
            kind = d.get("type")
            if kind == "assistant":
                content = (d.get("message") or {}).get("content")
                for b in content if isinstance(content, list) else []:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "text":
                        text = str(b.get("text") or "")
                        texts.append(text)
                        if turns:
                            turns[-1]["texts"].append(text)
                    elif b.get("type") == "tool_use":
                        name = b.get("name")
                        inp = b.get("input") if isinstance(b.get("input"), dict) else {}
                        calls.append((name, inp, cwd))
                        if turns and (name in CHANGE_TOOLS or name in DELEGATE_TOOLS
                                      or (name == "Bash" and git_commits(str(inp.get("command") or "")))):
                            turns[-1]["worked"] = True
                continue
            htext = human_text(d)
            if htext is not None:
                if first_human is None:
                    first_human = htext
                turns.append({"texts": [], "worked": False})
            is_card, card_version = hook_card(d)
            if is_card:
                card = True
                version = version or card_version
    if first is None:
        return None, "period"
    if first_human is None:
        return None, "no human message"
    if any(first_human.startswith(p) for p in eval_prompts):
        return None, "eval"

    # Plugin directories: every cache path a call names, and the checkout this command runs from.
    dirs = {}
    for name, inp, _ in calls:
        for m in CACHE_DIR.finditer(json.dumps(inp, ensure_ascii=False)):
            dirs[os.path.realpath(os.path.expanduser(m.group(0)))] = m.group(1) if VERSION.fullmatch(m.group(1)) else None
    checkout = os.path.realpath(ROOT)
    dirs.setdefault(checkout, None)
    opened, path_version = [], None
    for name, inp, cwd_at in calls:
        for pdir, ver in dirs.items():
            for rel in opened_by(name, inp, pdir, cwd_at):
                opened.append(rel)
                if ver and not rel.startswith("skill:") and path_version is None:
                    path_version = ver

    known = {os.path.basename(p) for p in glob.glob(str(ROOT / "playbooks" / "*.md"))}
    known_skills = {"plumb"}
    for pdir in dirs:
        known.update(os.path.basename(p) for p in glob.glob(os.path.join(pdir, "playbooks", "*.md")))
        known_skills.update(f"plumb:{Path(p).parent.name}" for p in glob.glob(os.path.join(pdir, "skills", "*", "SKILL.md")))
    named, named_skill, skipped, any_line = [], [], False, False
    for text_line in unfenced_lines(texts):
        value = line_value(PLAYBOOK_LINE, text_line)
        if value is None:
            continue
        any_line = True
        if SKIP.match(value):
            skipped = True
            continue
        # The file is the first word of the value; a later `.md` is part of the goal. A skill name is not a playbook.
        word = first_word(value)
        if word.endswith(".md"):
            n = os.path.basename(word)
            n = n if n in known else OTHER
            if n not in named:
                named.append(n)
        elif SKILL_NAME.match(word) and word not in named_skill:
            named_skill.append(word)

    judge = any(judge_ok(line_value(JUDGE_LINE, t)) for t in unfenced_lines(texts))

    def was_opened(n):
        return n != OTHER and any(o.startswith("playbooks/") and os.path.basename(o) == n for o in opened)

    changed = any(n in CHANGE_TOOLS or (n == "Bash" and git_commits(str(i.get("command") or ""))) for n, i, _ in calls)
    delegated = any(n in DELEGATE_TOOLS for n, _, _ in calls)
    not_opened = [n for n in named if not was_opened(n)]
    return {
        "id": clean(Path(path).stem, "0-9A-Za-z_-"),
        "records": records,
        "version": version or path_version or UNKNOWN,
        "lane": is_lane(first_human),
        "card": card,
        "named": named,
        "named_skill": named_skill,
        "named_opened": bool(named) and not not_opened,
        "not_opened": not_opened,
        "skipped": skipped and not named,
        "skipped_changed": skipped and not named and (changed or delegated),
        "no_line": (changed or delegated) and not any_line,
        "changed": changed,
        "delegated": delegated,
        "worked": changed or delegated,
        "judge": judge,
        "work_turns": sum(t["worked"] for t in turns),
        "work_turns_line": sum(
            t["worked"] and any(line_value(PLAYBOOK_LINE, ln) is not None for ln in unfenced_lines(t["texts"]))
            for t in turns
        ),
        "skills_opened": sorted({o[6:] for o in opened if o.startswith("skill:") and o[6:] in known_skills}),
    }, None


def transcripts(dirs, since):
    for d in dirs:
        for p in sorted(glob.glob(os.path.join(os.path.expanduser(d), "*", "*.jsonl"))):
            # A transcript is last written no earlier than its first record: older than the period's start cannot be in it.
            try:
                if date.fromtimestamp(os.path.getmtime(p)) < since:
                    continue
            except OSError:
                continue
            yield p


def column(sessions):
    n_named = [s for s in sessions if s["named"]]
    not_opened = Counter(f for s in sessions for f in s["not_opened"])
    skills = Counter(sk for s in sessions for sk in s["skills_opened"])
    return {
        "sessions": len(sessions),
        "card": sum(s["card"] for s in sessions),
        "named": len(n_named),
        "named_skill": sum(bool(s["named_skill"]) for s in sessions),
        "named_opened": sum(s["named_opened"] for s in sessions),
        "named_not_opened": sum(bool(s["not_opened"]) for s in sessions),
        "skipped": sum(s["skipped"] for s in sessions),
        "skipped_changed": sum(s["skipped_changed"] for s in sessions),
        "no_line": sum(s["no_line"] for s in sessions),
        "changed": sum(s["worked"] for s in sessions),
        "judge": sum(s["worked"] and s["judge"] for s in sessions),
        "work_turns": sum(s["work_turns"] for s in sessions),
        "work_turns_line": sum(s["work_turns_line"] for s in sessions),
        "skills_opened": dict(sorted(skills.items(), key=lambda kv: (-kv[1], kv[0]))),
        "not_opened_files": dict(sorted(not_opened.items(), key=lambda kv: (-kv[1], kv[0]))),
        "not_opened_sessions": [s["id"] for s in sessions if s["not_opened"]],
        "no_line_sessions": [s["id"] for s in sessions if s["no_line"]],
    }


def vkey(v):
    return (v == UNKNOWN, [int(x) if x.isdigit() else -1 for x in re.split(r"[.\-+]", v)], v)


def report(sessions, excluded, since, until):
    owner = [s for s in sessions if not s["lane"]]
    versions = sorted({s["version"] for s in owner}, key=vkey)
    cols = {v: column([s for s in owner if s["version"] == v]) for v in versions}
    cols["all"] = column(owner)
    cols["lanes"] = column([s for s in sessions if s["lane"]])
    return {"since": since.isoformat(), "until": until.isoformat(), "excluded": excluded, "columns": cols}


def cell(col, key):
    n = col[key]
    if key in ("sessions", "work_turns"):
        return str(n)
    if key == "judge":
        return f"{n}/{col['changed']}"
    if key == "work_turns_line":
        return f"{n}/{col['work_turns']}"
    text = f"{n}/{col['sessions']}"
    return text + f" ({n}/{col['named']} named)" if key == "named_opened" else text


def render(rep):
    cols = rep["columns"]
    names = list(cols)
    out = [f"plumb entry audit {rep['since']} to {rep['until']} (local dates; first record of each session; owner by version, lanes separate)", ""]
    labels = [label for _, label in ROWS]
    wide = max(len(x) for x in labels)
    cells = {k: [cell(cols[n], k) for n in names] for k, _ in ROWS}
    widths = [max(len(n), *(len(cells[k][i]) for k, _ in ROWS)) for i, n in enumerate(names)]
    out.append("  ".join(["".ljust(wide)] + [n.ljust(w) for n, w in zip(names, widths)]).rstrip())
    for k, label in ROWS:
        out.append("  ".join([label.ljust(wide)] + [c.ljust(w) for c, w in zip(cells[k], widths)]).rstrip())
    allc = cols["all"]
    if allc["not_opened_files"]:
        out += ["", "named, not opened, by file: " + ", ".join(f"{f} {n}" for f, n in allc["not_opened_files"].items())]
    if allc["skills_opened"]:
        out.append("skills opened: " + ", ".join(f"{k} {v}" for k, v in allc["skills_opened"].items()))
    for key, label in (("not_opened_sessions", "named, not opened"), ("no_line_sessions", "no line")):
        ids = allc[key]
        if ids:
            out.append(f"{label}, sessions: " + " ".join(ids[:10]) + (f" (+{len(ids) - 10} more)" if len(ids) > 10 else ""))
    ex = rep["excluded"]
    out += ["", "not counted: " + ", ".join(f"{k} {ex[k]}" for k in ("eval", "no human message", "unreadable") if ex.get(k)) if any(ex.values()) else "not counted: none"]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="Count whether plumb's entry fired in real Claude Code sessions on this machine. "
                                 "Prints counts, playbook file names, versions and session ids only.")
    ap.add_argument("--since", required=True, type=date.fromisoformat, help="first day, YYYY-MM-DD (local time)")
    ap.add_argument("--until", type=date.fromisoformat, default=None, help="last day, YYYY-MM-DD (default: today)")
    ap.add_argument("--projects-dir", action="append", default=None,
                    help="a Claude Code projects directory (default ~/.claude/projects; repeatable)")
    ap.add_argument("--json", action="store_true", help="print the rows as JSON instead of the table")
    a = ap.parse_args()
    until = a.until or date.today()
    if until < a.since:
        ap.error("--until is before --since")
    dirs = a.projects_dir or ["~/.claude/projects"]
    if not any(os.path.isdir(os.path.expanduser(d)) for d in dirs):
        print("plumb-entry-audit: no projects directory found; pass --projects-dir", file=sys.stderr)
        return 2
    prompts = [c["prompt"].strip() for c in load_cases(str(ROOT / "evals/process/cases.csv")) if c.get("prompt", "").strip()]
    # The same session can sit in two project directories (a directory moved or renamed): count it once,
    # from the copy with the most records.
    best, left_out = {}, {}
    for p in transcripts(dirs, a.since):
        sid = clean(Path(p).stem, "0-9A-Za-z_-")
        try:
            s, why = read_session(p, a.since, until, prompts)
        except OSError:
            s, why = None, "unreadable"
        if s:
            if sid not in best or s["records"] > best[sid]["records"]:
                best[sid] = s
        elif why != "period":
            left_out[sid] = why
    sessions = list(best.values())
    excluded = dict(Counter(why for sid, why in left_out.items() if sid not in best))
    rep = report(sessions, excluded, a.since, until)
    print(json.dumps(rep, ensure_ascii=False, indent=2) if a.json else render(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
