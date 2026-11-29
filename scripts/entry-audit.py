#!/usr/bin/env python3
"""Did plumb's entry fire in real sessions? Read Claude Code transcripts on this machine and count it.

process-eval measures the entry on fixed prompts in a fixture repository. This reads the owner's own
sessions: the `playbook: <file>` or `playbook: skip: <reason>` line each session wrote, and whether the
playbook it named was opened in the same session. Nothing is judged about whether the named playbook was
the right one.

Read-only, no network, nothing written. Prints counts, playbook file names, plumb versions and session
ids; never prompt text, assistant text, file contents or paths outside the plugin. The line regex and the
rules for what counts as opening plumb are process-eval.py's, imported, not copied.
"""
import argparse, glob, json, os, re, runpy, sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
pe = runpy.run_path(str(ROOT / "scripts" / "process-eval.py"))
PLAYBOOK_LINE, line_value, opened_by, load_cases = pe["PLAYBOOK_LINE"], pe["line_value"], pe["opened_by"], pe["load_cases"]

CHANGE_TOOLS = ("Edit", "Write", "NotebookEdit")
DELEGATE_TOOLS = ("Agent", "Task")
CARD = "plumb session card"
CARD_VERSION = re.compile(r"plumb session card \(plumb ([^;\s)]+);")
# Any path under .../plugins/cache/plumb/plumb/<version>/ that a tool call names.
CACHE_DIR = re.compile(r"(?:~|/)[^\s'\"`;|&()<>\\]*?/plugins/cache/plumb/plumb/([^/\s'\"`;|&()<>\\]+)")
GIT_COMMIT = re.compile(r"\bgit\b[^\n;&|]*\bcommit\b")
SKIP = re.compile(r"skip\s*:", re.I)
MD_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._\-]*\.md\b")
SKILL_NAME = re.compile(r"\bplumb:[A-Za-z0-9\-]+")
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


def card_text(d):
    """Where hook output can show up: attachment and system records whole, user records outside tool results."""
    kind = d.get("type")
    if kind in ("attachment", "system"):
        return json.dumps(d, ensure_ascii=False)
    if kind == "user":
        content = (d.get("message") or {}).get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return "\n".join(str(b.get("text") or "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def read_session(path, since, until, eval_prompts):
    """One transcript in, one row out; or (None, reason) when it is not a session of the period."""
    first, cwd = None, "/"
    calls, texts, first_human, card, version = [], [], None, False, None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                d = json.loads(line)
            except (json.JSONDecodeError, ValueError):
                continue
            if not isinstance(d, dict):
                continue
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
                        texts.append(str(b.get("text") or ""))
                    elif b.get("type") == "tool_use":
                        calls.append((b.get("name"), b.get("input") if isinstance(b.get("input"), dict) else {}, cwd))
                continue
            if first_human is None:
                first_human = human_text(d)
            if kind in ("attachment", "system", "user"):
                body = card_text(d)
                if CARD in body:
                    card = True
                    m = CARD_VERSION.search(body)
                    if m and version is None:
                        version = clean(m.group(1), "0-9A-Za-z.+_-") or None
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
            dirs[os.path.realpath(os.path.expanduser(m.group(0)))] = m.group(1)
    checkout = os.path.realpath(ROOT)
    dirs.setdefault(checkout, None)
    opened, path_version = [], None
    for name, inp, cwd_at in calls:
        for pdir, ver in dirs.items():
            for rel in opened_by(name, inp, pdir, cwd_at):
                opened.append(rel)
                if ver and not rel.startswith("skill:") and path_version is None:
                    path_version = clean(ver, "0-9A-Za-z.+_-") or None

    known = {os.path.basename(p) for p in glob.glob(str(ROOT / "playbooks" / "*.md"))}
    for pdir in dirs:
        known.update(os.path.basename(p) for p in glob.glob(os.path.join(pdir, "playbooks", "*.md")))
    named, skipped, any_line = [], False, False
    for text_line in "\n".join(texts).splitlines():
        value = line_value(PLAYBOOK_LINE, text_line)
        if value is None:
            continue
        any_line = True
        if SKIP.match(value):
            skipped = True
            continue
        found = [os.path.basename(n) for n in MD_NAME.findall(value)] + SKILL_NAME.findall(value)
        for n in found:
            n = n if n in known or n.startswith("plumb:") else OTHER
            if n not in named:
                named.append(n)

    def was_opened(n):
        if n.startswith("plumb:"):
            return "skill:" + n in opened
        return n != OTHER and any(o.startswith("playbooks/") and os.path.basename(o) == n for o in opened)

    changed = any(n in CHANGE_TOOLS or (n == "Bash" and GIT_COMMIT.search(str(i.get("command") or ""))) for n, i, _ in calls)
    delegated = any(n in DELEGATE_TOOLS for n, _, _ in calls)
    not_opened = [n for n in named if not was_opened(n)]
    return {
        "id": clean(Path(path).stem, "0-9A-Za-z_-"),
        "version": version or path_version or UNKNOWN,
        "card": card,
        "named": named,
        "named_opened": bool(named) and not not_opened,
        "not_opened": not_opened,
        "skipped": skipped and not named,
        "skipped_changed": skipped and not named and (changed or delegated),
        "no_line": (changed or delegated) and not any_line,
        "changed": changed,
        "delegated": delegated,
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
    return {
        "sessions": len(sessions),
        "card": sum(s["card"] for s in sessions),
        "named": len(n_named),
        "named_opened": sum(s["named_opened"] for s in sessions),
        "named_not_opened": sum(bool(s["not_opened"]) for s in sessions),
        "skipped": sum(s["skipped"] for s in sessions),
        "skipped_changed": sum(s["skipped_changed"] for s in sessions),
        "no_line": sum(s["no_line"] for s in sessions),
        "not_opened_files": dict(sorted(not_opened.items(), key=lambda kv: (-kv[1], kv[0]))),
        "not_opened_sessions": [s["id"] for s in sessions if s["not_opened"]],
        "no_line_sessions": [s["id"] for s in sessions if s["no_line"]],
    }


def vkey(v):
    return (v == UNKNOWN, [int(x) if x.isdigit() else -1 for x in re.split(r"[.\-+]", v)], v)


def report(sessions, excluded, since, until):
    versions = sorted({s["version"] for s in sessions}, key=vkey)
    cols = {v: column([s for s in sessions if s["version"] == v]) for v in versions}
    cols["all"] = column(sessions)
    return {"since": since.isoformat(), "until": until.isoformat(), "excluded": excluded, "columns": cols}


def cell(col, key):
    n = col[key]
    if key == "sessions":
        return str(n)
    text = f"{n}/{col['sessions']}"
    return text + f" ({n}/{col['named']} named)" if key == "named_opened" else text


def render(rep):
    cols = rep["columns"]
    names = list(cols)
    out = [f"plumb entry audit {rep['since']} to {rep['until']} (local dates; first record of each session)", ""]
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
    sessions, excluded = [], Counter()
    for p in transcripts(dirs, a.since):
        try:
            s, why = read_session(p, a.since, until, prompts)
        except OSError:
            excluded["unreadable"] += 1
            continue
        if s:
            sessions.append(s)
        elif why != "period":
            excluded[why] += 1
    rep = report(sessions, dict(excluded), a.since, until)
    print(json.dumps(rep, ensure_ascii=False, indent=2) if a.json else render(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
