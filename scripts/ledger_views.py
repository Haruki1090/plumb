"""Views of the ledger: time, cost and model per task, as tables in a directory.

    plumb-ledger views --since <day> --until <day> --out <dir> [--changes <jsonl>]... [--prs <json>]...
                       [--gap-minutes 30] [--repo <owner/name>] [--timezone <tz>] [--base-branch <name>]...

Reads what `plumb-ledger report` reads (local records and the store's refs) and writes, under
--out only, README.md, tasks.md/.csv, days.md/.csv, models.md/.csv, agents.md/.csv and sessions.csv. The Markdown
tables are for reading on GitHub (the 50 costliest rows); the CSV files hold every row. The same
records give the same bytes. Nothing is pushed: publishing is the caller's job.

Active time is measured per session, not per request. The requests of one session (the main
transcript and its subagents together) sorted by time form a timeline. Two consecutive requests at
most `gap` apart are one stretch of work: the interval between them is active and is credited to the
task of the later request. A longer gap is idle and counts nowhere; the first request of a stretch
adds nothing. Parallel sessions on one task each add their own time (it is effort, not calendar
time); the span (first to last request of the task) is shown beside it.

Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import io
import os
import tempfile
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from ledger_cost import (ADVISOR_ROLES, LedgerError, TOKEN_FIELDS, add_source_arguments, calling_thread,
                         canonical_repositories, contract_timezone, day_range, format_time,
                         gather, load_prices, load_prs, money, parse_day, parse_time, place_request, price_request,
                         repo_key,
                         scope_period, session_map, zone_for)

DEFAULT_GAP_MINUTES = 30
TOP_ROWS = 50
FAMILIES = ("fable", "mythos", "opus", "sonnet", "haiku", "other")
GENERATED = ("README.md", "tasks.md", "tasks.csv", "days.md", "days.csv", "models.md", "models.csv",
             "agents.md", "agents.csv", "sessions.csv")
STATE_ORDER = {"pull_request": 0, "branch": 1, "no_pull_request": 2, "ambiguous": 3, "unknown_attribution": 4}
STATE_LABEL = {"pull_request": "", "branch": "", "no_pull_request": "none", "ambiguous": "ambiguous",
               "unknown_attribution": "unknown"}
AGENTS_NOTE = [
    "Sorted by cost. One row is a role (main, subagent or advisor), an agent type and a model; a thread that used two "
    "models is counted in both rows. A thread is a session (main) or one agent of a session (subagent). "
    "Context is input + cache read + cache writes of one request; the medians are over the row's threads. "
    "A request with a missing part has an unknown context, not 0: it is left out of the medians (a thread "
    "whose first request is unknown has no first, and one with any unknown request has no peak), and a median "
    "with no thread left is `-`.",
    "",
    "An advisor row holds the requests the advisor tool sent to a second model. Its agent type is the caller's "
    "(`-` for the main session, `unknown` for a subagent whose type is not known). An advisor request is not a "
    "thread and is in no thread's figures, so the row has 0 threads and no median.",
    "",
    "How to read it: an agent type runs on the main thread's model when neither the call, the agent's "
    "definition nor `CLAUDE_CODE_SUBAGENT_MODEL` decides its model. The table cannot "
    "show whether a model is inherited or set. When a subagent row's Model equals the main row's Model for the "
    "same period, check whether that agent type sets a model."]
ZERO = Decimal(0)
MICRO = timedelta(microseconds=1)


# ---------------------------------------------------------------- active time

def active_credits(records: list[dict[str, Any]], gap: timedelta) -> list[timedelta]:
    """Per record (same positions as `records`), the interval it ends: the time since the previous
    request of its session when that is at most `gap`, else nothing. A record without a time
    is outside every timeline and gets nothing. Sessions are (runtime, session); the main transcript
    and its subagents share one, so requests in parallel do not count twice."""
    timelines: dict[tuple[str, str], list[tuple[datetime, int]]] = {}
    for index, record in enumerate(records):
        moment = parse_time(record["time"])
        if moment is not None:
            timelines.setdefault((record["runtime"], record["session"]), []).append((moment, index))
    credits = [timedelta(0)] * len(records)
    for rows in timelines.values():
        rows.sort()
        for (before, _), (after, index) in zip(rows, rows[1:]):
            if after - before <= gap:
                credits[index] = after - before
    return credits


# ---------------------------------------------------------------- formatting

def family_of(model: str | None) -> str:
    low = (model or "").lower()
    return next((name for name in FAMILIES[:-1] if name in low), "other")


def minutes_text(span: timedelta) -> str:
    """Minutes with one decimal, for CSV."""
    value = Decimal(span // MICRO) / Decimal(60_000_000)
    return format(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP), "f")


def duration_text(span: timedelta) -> str:
    """Whole minutes for reading: 35m, 2h 05m, 3d 4h."""
    minutes = (span // MICRO + 30_000_000) // 60_000_000
    if minutes < 60:
        return f"{minutes}m"
    hours, minutes = divmod(minutes, 60)
    if hours < 48:
        return f"{hours}h {minutes:02d}m"
    days, hours = divmod(hours, 24)
    return f"{days}d {hours}h"


def fixed(value: Decimal | None) -> str:
    """Money for CSV: six decimals, no sign of rounding beyond that, empty when unknown."""
    if value is None:
        return ""
    return format(value.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP), "f")


def percent(part: Decimal, whole: Decimal) -> str:
    if not whole:
        return "n/a"
    return f"{(part / whole * 100).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)}%"


def md_cell(value: Any) -> str:
    """A table cell: a backslash and `|` are escaped and a line break becomes <br>, so that a value
    never ends the cell or the row."""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return text.replace("\\", "\\\\").replace("|", "\\|").replace("\n", "<br>")


def md_table(headers: list[str], rows: list[list[Any]], right: set[int] | None = None) -> list[str]:
    right = right or set()
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join("---:" if i in right else "---" for i in range(len(headers))) + "|"]
    out += ["| " + " | ".join(md_cell(cell) for cell in row) + " |" for row in rows]
    return out


def csv_text(headers: list[str], rows: list[list[Any]]) -> str:
    """RFC 4180: comma-separated, CRLF, a field with a comma, quote or line break is quoted."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(headers)
    writer.writerows(rows)
    return buffer.getvalue()


# ---------------------------------------------------------------- accumulation

class Acc:
    """The sums of one row of a table."""

    def __init__(self) -> None:
        self.requests = 0
        self.unknown_cost = 0
        self.cost = ZERO
        self.family: dict[str, Decimal] = {}
        self.main = ZERO
        self.sub = ZERO
        self.active = timedelta(0)
        self.first: datetime | None = None
        self.last: datetime | None = None
        self.sessions: set[tuple[str, str]] = set()
        self.attribution: Counter[str] = Counter()
        self.heads: set[str] = set()
        self.repositories: set[str] = set()
        self.branches: set[str] = set()
        self.remotes: set[str] = set()
        self.pulls: set[str] = set()
        self.tokens: Counter[str] = Counter()

    def add(self, record: dict[str, Any], moment: datetime, amount: Decimal | None, active: timedelta) -> None:
        self.requests += 1
        self.active += active
        self.first = moment if self.first is None else min(self.first, moment)
        self.last = moment if self.last is None else max(self.last, moment)
        self.sessions.add((record["runtime"], record["session"]))
        if amount is None:
            self.unknown_cost += 1
        else:
            self.cost += amount
            name = family_of(record["model"])
            self.family[name] = self.family.get(name, ZERO) + amount
            if calling_thread(record) == "main":
                self.main += amount
            else:
                self.sub += amount
        for key in TOKEN_FIELDS:
            if record[key] is not None:
                self.tokens[key] += record[key]

    @property
    def unpriced(self) -> bool:
        """Every request of the row has a cost that cannot be known: the row has no cost to show,
        which is not the same as a cost of zero."""
        return self.requests > 0 and self.unknown_cost == self.requests

    @property
    def span(self) -> timedelta:
        return (self.last - self.first) if self.first and self.last else timedelta(0)


class AgentAcc(Acc):
    """One row of the agents table: a (role, agent type, model) group, and for each thread that ran in
    it the context of its first request and the largest context of any of its requests."""

    def __init__(self) -> None:
        super().__init__()
        self.threads: dict[tuple, list[Any]] = {}

    def add_thread(self, thread: tuple, record: dict[str, Any], moment: datetime, order: int) -> None:
        """A request whose context is not fully known (a part is None) has an unknown context, not 0:
        the thread's first is unknown when its first request is unknown, and its peak is unknown when
        any of its requests is."""
        parts = [record[key] for key in ("input", "cache_read", "cache_write_5m", "cache_write_1h")]
        context = None if any(part is None for part in parts) else sum(parts)
        seen = self.threads.get(thread)
        if seen is None:
            self.threads[thread] = [(moment, order), context, context]
            return
        if (moment, order) < seen[0]:
            seen[0], seen[1] = (moment, order), context
        seen[2] = None if context is None or seen[2] is None else max(seen[2], context)

    def median(self, column: int) -> int | None:
        """Median of the first (1) or peak (2) context over the threads where it is known, a half
        rounded up; None when no thread has it known."""
        values = sorted(row[column] for row in self.threads.values() if row[column] is not None)
        if not values:
            return None
        middle = len(values) // 2
        if len(values) % 2:
            return values[middle]
        return (values[middle - 1] + values[middle] + 1) // 2


def agent_key(record: dict[str, Any]) -> tuple[str, str, str]:
    """(role, agent type, model) of a request. A main request has no agent type; neither has a
    subagent request whose transcript did not say. The advisor requests of both callers are the role
    `advisor`, with the caller's type: `-` for the main session, `unknown` for a subagent whose
    transcript did not say."""
    model = record["model"] or "unknown model"
    if record["role"] == "main":
        return "main", "-", model
    if record["role"] == "advisor":
        return "advisor", "-", model
    if record["role"] == "advisor_subagent":
        return "advisor", record["agent_type"] or "unknown", model
    return "subagent", record["agent_type"] or "-", model


def thread_key(record: dict[str, Any]) -> tuple:
    """A main thread is a session; a subagent thread is one agent of a session. Subagent requests
    without an agent id are one thread per session."""
    if record["role"] == "main":
        return record["runtime"], record["session"]
    return record["runtime"], record["session"], record["agent_id"]


def task_key(placed: Any, repository: str | None) -> tuple[str, str, str, int]:
    """(state, repository, head ref, pull request number) of where a request goes; `repository` is
    the spelling shown for the placed repository."""
    if placed.kind == "pr":
        return "pull_request", repository, "", placed.number
    if placed.kind == "branch":
        return "branch", repository, placed.branch, 0
    if placed.kind == "unknown":
        return "unknown_attribution", "", "", 0
    return ("ambiguous" if placed.kind == "ambiguous" else "no_pull_request"), repository, placed.branch, 0


WHERE_ORDER = ("pull_request", "base_branch", "branch", "ambiguous", "unknown_attribution")
WHERE_LABEL = {"pull_request": "On a pull request's branch (or moved to one through its session)",
               "base_branch": "On a base branch", "branch": "On another branch",
               "ambiguous": "Ambiguous (two open pull requests for the head ref)",
               "unknown_attribution": "Unknown (repository or branch unknown)"}


def base_branches(pulls: dict | None, named: list[str]) -> tuple[set[str], dict[str, set[str]]]:
    """(names that are a base branch in every repository, repo_key -> the branches its pull requests
    target). The first is what the caller named (`--base-branch`); the second is read from `--prs`."""
    per_repo: dict[str, set[str]] = {}
    for (repository, _head), rows in (pulls or {}).items():
        for pull in rows:
            if pull.get("base"):
                per_repo.setdefault(repository, set()).add(pull["base"])
    return set(named), per_repo


def where_of(state: str, record: dict[str, Any], bases: tuple[set[str], dict[str, set[str]]]) -> str:
    """Where a request's cost was spent. A request that reached a pull request is that pull request's;
    of the rest, one whose branch is a base branch is told apart from one on any other branch, because
    work done on the base branch (a coordinator, a session that opens several pull requests) is cost no
    per-pull-request figure contains."""
    if state in ("pull_request", "ambiguous", "unknown_attribution"):
        return state
    everywhere, per_repo = bases
    branch = record["branch"]
    if branch in everywhere or branch in per_repo.get(repo_key(record["repository"]), ()):
        return "base_branch"
    return "branch"


def merged_in_period(pulls: dict | None, zone: Any, days: list[date], repository: str | None) -> int | None:
    """How many pull requests of `--prs` were merged on a day of the period (those of `repository`
    when the views are scoped); None when it cannot be known (no `--prs`, or a file without merged_at)."""
    if pulls is None or not days:
        return None
    count, known = 0, False
    for (name, _head), rows in pulls.items():
        if repository and name != repo_key(repository):
            continue
        for pull in rows:
            known = known or pull.get("merged_known", False)
            if pull.get("merged") and days[0] <= pull["merged"].astimezone(zone).date() <= days[-1]:
                count += 1
    return count if known else None


def build(found: dict[str, Any], pulls: dict | None, sessions: Any, versions: list[dict[str, Any]], now: datetime,
          gap: timedelta, zone: Any, days: list[date], base_names: list[str] | None = None) -> dict[str, Any]:
    """Pure: the gathered records in, the rows of every table and the counts out."""
    merged = found["merged"]
    bases = base_branches(pulls, base_names or [])
    where: dict[str, Acc] = {}
    credits = active_credits(merged, gap)
    heads: dict[tuple[str, int], str] = {}
    for (repository, head), rows in (pulls or {}).items():
        for pull in rows:
            heads.setdefault((repo_key(repository), pull["number"]), head)

    tasks: dict[tuple[str, str, str, int], Acc] = {}
    models: dict[str, Acc] = {}
    per_day: dict[date, Acc] = {day: Acc() for day in days}
    per_session: dict[tuple[str, str], Acc] = {}
    agents: dict[tuple[str, str, str], AgentAcc] = {}
    counts: Counter[str] = Counter()
    total = Acc()
    placements = {index: place_request(merged[index], parse_time(merged[index]["time"]), pulls, now, sessions)
                  for index in found["in_period_index"]}
    spelling = canonical_repositories(placed.repository for placed in placements.values())
    for index in found["in_period_index"]:
        record = merged[index]
        moment = parse_time(record["time"])
        cost = price_request(record, versions)
        amount = sum(cost.values(), ZERO) if cost is not None else None
        placed = placements[index]
        repository = spelling.get(repo_key(placed.repository), placed.repository)
        key = task_key(placed, repository)
        counts["session_ambiguous"] += placed.session_ambiguous
        counts[key[0]] += 1
        counts["session_assigned"] += placed.via == "session"
        head = placed.head_ref or heads.get((repo_key(placed.repository), placed.number or 0))
        label = "session" if placed.via == "session" else record["attribution_source"]
        day = moment.astimezone(zone).date()
        session_key = (record["runtime"], record["session"])
        for acc in (total, tasks.setdefault(key, Acc()), models.setdefault(record["model"] or "unknown model", Acc()),
                    per_day.setdefault(day, Acc()), per_session.setdefault(session_key, Acc()),
                    where.setdefault(where_of(key[0], record, bases), Acc())):
            acc.add(record, moment, amount, credits[index])
        agent = agents.setdefault(agent_key(record), AgentAcc())
        agent.add(record, moment, amount, credits[index])
        if record["role"] not in ADVISOR_ROLES:   # a call to a second model, not a request of a thread
            agent.add_thread(thread_key(record), record, moment, index)
        task = tasks[key]
        task.attribution[label] += 1
        if head and key[0] == "pull_request":
            task.heads.add(head)
        session = per_session[session_key]
        if record["remote_session"]:
            session.remotes.add(record["remote_session"])
        if record["repository"]:
            session.repositories.add(spelling.get(repo_key(record["repository"]), record["repository"]))
        if record["branch"]:
            session.branches.add(record["branch"])
        if key[0] == "pull_request":
            session.pulls.add(f"{repository}#{placed.number}")
    return {"total": total, "tasks": tasks, "models": models, "days": per_day, "sessions": per_session,
            "agents": agents, "counts": counts, "where": where,
            "base_names": sorted(bases[0] | set().union(*bases[1].values())),
            "merged_pulls": merged_in_period(pulls, zone, days, (found["scope"] or {}).get("repository"))}


# ---------------------------------------------------------------- tables

def pull_text(key: tuple[str, str, str, int]) -> str:
    return f"#{key[3]}" if key[0] == "pull_request" else STATE_LABEL[key[0]]


def family_cells(acc: Acc) -> list[str]:
    return [fixed(acc.family.get(name)) for name in FAMILIES]


def family_text(acc: Acc) -> str:
    parts = [(name, acc.family[name]) for name in FAMILIES if name in acc.family]
    return ", ".join(f"{name} {money(value)}" for name, value in sorted(parts, key=lambda p: (-p[1], p[0])))


def cost_text(acc: Acc, value: Decimal | None = None) -> str:
    """Markdown cost: `unpriced` when no request of the row has a price, else the sum of the priced
    ones and, when some are not, how many."""
    if acc.unpriced:
        return "unpriced"
    return money(acc.cost if value is None else value) + (f" (+{acc.unknown_cost} unpriced)" if acc.unknown_cost else "")


def cost_cell(acc: Acc, value: Decimal | None = None) -> str:
    """CSV cost: empty when no request of the row has a price."""
    return "" if acc.unpriced else fixed(acc.cost if value is None else value)


def task_order(item: tuple[tuple[str, str, str, int], Acc]) -> tuple:
    key, acc = item
    return (-acc.cost, STATE_ORDER[key[0]], key[1], key[2], key[3])


def attribution_text(acc: Acc) -> str:
    return " ".join(f"{name}:{count}" for name, count in sorted(acc.attribution.items()))


def tasks_tables(data: dict[str, Any]) -> tuple[list[str], list[list[Any]], list[str], list[list[Any]]]:
    ordered = sorted(data["tasks"].items(), key=task_order)
    csv_rows, md_rows = [], []
    for key, acc in ordered:
        head = key[2] or "; ".join(sorted(acc.heads))
        csv_rows.append([key[1], head, key[3] or "", key[0], attribution_text(acc), len(acc.sessions), acc.requests,
                         acc.unknown_cost, minutes_text(acc.active), minutes_text(acc.span), cost_cell(acc),
                         *family_cells(acc), cost_cell(acc, acc.main), cost_cell(acc, acc.sub),
                         format_time(acc.first), format_time(acc.last)])
        md_rows.append([key[1] or "-", head or "-", pull_text(key) or "-", attribution_text(acc), len(acc.sessions),
                        acc.requests, duration_text(acc.active), duration_text(acc.span), cost_text(acc),
                        family_text(acc) or "-",
                        "unpriced" if acc.unpriced else f"{money(acc.main)} / {money(acc.sub)}"])
    csv_headers = ["repository", "head_ref", "pull_request", "state", "attribution", "sessions", "requests",
                   "unknown_cost_requests", "active_minutes", "span_minutes", "cost_usd",
                   *[f"cost_{name}" for name in FAMILIES], "cost_main", "cost_subagent", "first_request", "last_request"]
    md_headers = ["Repository", "Head ref", "Pull request", "Attribution", "Sessions", "Requests", "Active", "Span",
                  "Cost", "By model family", "Main / subagent"]
    return csv_headers, csv_rows, md_headers, md_rows


def models_tables(data: dict[str, Any]) -> tuple[list[str], list[list[Any]], list[str], list[list[Any]]]:
    ordered = sorted(data["models"].items(), key=lambda item: (-item[1].cost, item[0]))
    whole = data["total"].cost
    csv_rows, md_rows = [], []
    for name, acc in ordered:
        share = fixed_share(acc.cost, whole)
        csv_rows.append([name, family_of(name), acc.requests, acc.unknown_cost, cost_cell(acc), "" if acc.unpriced else share,
                         *[acc.tokens[key] for key in TOKEN_FIELDS]])
        md_rows.append([name, acc.requests, cost_text(acc), "-" if acc.unpriced else percent(acc.cost, whole),
                        *[f"{acc.tokens[key]:,}" for key in TOKEN_FIELDS]])
    csv_headers = ["model", "family", "requests", "unknown_cost_requests", "cost_usd", "share", *TOKEN_FIELDS]
    md_headers = ["Model", "Requests", "Cost", "Share", "Input", "Output", "Cache read", "Cache write 5m", "Cache write 1h"]
    return csv_headers, csv_rows, md_headers, md_rows


def fixed_share(part: Decimal, whole: Decimal) -> str:
    return format((part / whole).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP), "f") if whole else ""


def days_tables(data: dict[str, Any]) -> tuple[list[str], list[list[Any]], list[str], list[list[Any]]]:
    csv_rows, md_rows = [], []
    for day in sorted(data["days"]):
        acc = data["days"][day]
        csv_rows.append([day.isoformat(), acc.requests, acc.unknown_cost, minutes_text(acc.active), cost_cell(acc),
                         *family_cells(acc)])
        md_rows.append([day.isoformat(), acc.requests, duration_text(acc.active), cost_text(acc), family_text(acc) or "-"])
    csv_headers = ["date", "requests", "unknown_cost_requests", "active_minutes", "cost_usd",
                   *[f"cost_{name}" for name in FAMILIES]]
    md_headers = ["Day", "Requests", "Active", "Cost", "By model family"]
    return csv_headers, csv_rows, md_headers, md_rows


def agents_tables(data: dict[str, Any]) -> tuple[list[str], list[list[Any]], list[str], list[list[Any]]]:
    ordered = sorted(data["agents"].items(), key=lambda item: (-item[1].cost, item[0]))
    whole = data["total"].cost
    csv_rows, md_rows = [], []
    for (role, agent_type, model), acc in ordered:
        first, peak = acc.median(1), acc.median(2)
        csv_rows.append([role, agent_type, model, len(acc.threads), acc.requests, acc.unknown_cost, cost_cell(acc),
                         "" if acc.unpriced else fixed_share(acc.cost, whole), first, peak])
        md_rows.append([role, agent_type, model, len(acc.threads), acc.requests, cost_text(acc),
                        "-" if acc.unpriced else percent(acc.cost, whole), "-" if first is None else f"{first:,}",
                        "-" if peak is None else f"{peak:,}"])
    csv_headers = ["role", "agent_type", "model", "threads", "requests", "unknown_cost_requests", "cost_usd", "share",
                   "median_first_context", "median_peak_context"]
    md_headers = ["Role", "Agent type", "Model", "Threads", "Requests", "Cost", "Share", "Median first context",
                  "Median peak context"]
    return csv_headers, csv_rows, md_headers, md_rows


def sessions_csv(data: dict[str, Any]) -> str:
    rows = []
    for (runtime, session), acc in sorted(data["sessions"].items(), key=lambda item: (format_time(item[1].first), item[0])):
        rows.append([runtime, session, ";".join(sorted(acc.remotes)), ";".join(sorted(acc.repositories)),
                     ";".join(sorted(acc.branches)), format_time(acc.first), format_time(acc.last), acc.requests,
                     acc.unknown_cost, minutes_text(acc.active), cost_cell(acc), ";".join(sorted(acc.pulls))])
    return csv_text(["runtime", "session", "remote_session", "repositories", "branches", "first_request",
                     "last_request", "requests", "unknown_cost_requests", "active_minutes", "cost_usd",
                     "pull_requests"], rows)


def markdown_file(title: str, intro: list[str], headers: list[str], rows: list[list[Any]], csv_name: str,
                  right: set[int], keep_last: bool = False) -> str:
    """A table of at most TOP_ROWS rows (the first ones, or the last ones for rows in time order) and
    a line saying how many more the CSV holds."""
    shown = rows[-TOP_ROWS:] if keep_last else rows[:TOP_ROWS]
    rest = len(rows) - len(shown)
    if not rows:
        note = f"No rows. `{csv_name}` holds the same table."
    elif rest:
        note = f"{len(shown)} of {len(rows)} rows shown; {rest} more in `{csv_name}`."
    else:
        note = f"All {len(rows)} row{'' if len(rows) == 1 else 's'}; `{csv_name}` holds the same table."
    return "\n".join([f"# {title}", "", *intro, "", *md_table(headers, shown, right), "", note, ""])


def where_section(data: dict[str, Any], pulls: dict | None) -> list[str]:
    """Where the cost was spent, and the cost of the whole period per merged pull request. The median
    cost of a pull request's branch falls when work moves to the base branch; these two do not."""
    total, where = data["total"], data["where"]
    rows = [[WHERE_LABEL[name], f"{where[name].requests:,}", cost_text(where[name]), percent(where[name].cost, total.cost)]
            for name in WHERE_ORDER if name in where]
    names = data["base_names"]
    if names:
        base_line = "Base branches: " + ", ".join(f"`{name}`" for name in names) + "."
    else:
        base_line = ("Base branches: none named, so no request counts as on a base branch "
                     "(give `--base-branch NAME`, or `--prs`, whose pull requests name the branches they target).")
    if pulls is None:
        base_line += " Without `--prs` no pull request is looked up: every known branch is a base branch or another branch."
    count = data["merged_pulls"]
    if count is None:
        merged_line = ("Cost per merged pull request: not known (it needs `--prs` written by `plumb-ledger prs` of "
                       "0.25.0 or later, which keeps `merged_at`).")
    elif count == 0 or total.unpriced:
        merged_line = f"Pull requests merged in the period: {count}. Cost per merged pull request: n/a."
    else:
        merged_line = (f"Pull requests merged in the period: {count}. Cost per merged pull request: "
                       f"{money(total.cost / count)} (the cost of the whole period, not only of their branches, "
                       f"divided by {count}). The count is every pull request of `--prs` merged in the period, "
                       "whoever wrote it and whichever branch it targets; the cost is only what this ledger "
                       "recorded. Where others merge too, divide by the cohort of `plumb-ledger rework` instead.")
    return ["## Where the cost was spent", "",
            *md_table(["", "Requests", "Cost", "Share of the cost"], rows, {1, 2, 3}), "",
            base_line, "", merged_line, ""]


def readme(data: dict[str, Any], found: dict[str, Any], args: Any, label: str, gap_minutes: int,
           pulls: dict | None, sessions: Any) -> str:
    total, counts = data["total"], data["counts"]
    unknown_cost = total.unknown_cost
    in_period = found["in_period"]
    ids = {record["id"] for record in in_period if record["id"]}
    scope = found["scope"]
    coverage = found["pending_records"] == 0 and found["store_status"] in ("unset", "ok")
    hours = (Decimal(total.active // MICRO) / Decimal(3_600_000_000)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    if sessions is None:
        session_line = "skipped: no `--changes` given, so a request on the base branch or with an unknown branch stays unattributed."
    elif pulls is None:
        session_line = "skipped: `--changes` was given without `--prs`, so no branch is known to have no pull request."
    else:
        session_line = ("a request the branch rule leaves without a pull request goes to the one landed pull request "
                        "its cloud session produced; a session that produced several leaves it where it was.")
    lines = [
        "# Ledger views", "",
        f"Period {args.since} .. {args.until} (days in {label})"
        + (f", repository {scope['repository']} only" if scope else ", every repository") + ".",
        f"Active time: consecutive requests of one session at most {gap_minutes} minutes apart are one stretch of "
        f"work and the interval counts; a longer gap is idle and counts nowhere (`--gap-minutes`).",
        "Cost is list prices applied to recorded tokens. On a flat-rate plan it is not the bill; it compares tasks "
        "and models with each other. A request whose cost cannot be known is counted and never added as zero.", "",
        "## Totals", "",
        *md_table(["", ""], [
            ["Requests", f"{total.requests:,}"],
            ["Active time", f"{hours} h"],
            ["Cost", cost_text(total)],
            ["Requests with unknown cost (not in the cost)", f"{unknown_cost:,}"],
        ], {1}), "",
        *where_section(data, pulls),
        "## Not attributed, not known", "",
        *md_table(["", "Requests"], [
            ["Unknown attribution (repository or branch unknown)", counts["unknown_attribution"]],
            ["Ambiguous (two open pull requests for the head ref)", counts["ambiguous"]],
            ["No pull request (the branch has none, or it is the base branch)", counts["no_pull_request"]],
            ["Moved to a pull request through their session", counts["session_assigned"]],
            ["Left in place: their session produced several pull requests", counts["session_ambiguous"]],
            ["Without an id", sum(1 for record in in_period if record["id"] is None)],
            ["With an id that has conflicting copies", len(found["conflicts"] & ids)],
            ["Without a time (in no table)", found["outside_time"]],
            *([["Left out: other repositories", scope["other_repositories"]],
               ["Left out: repository unknown", scope["unknown_repository"]]] if scope else []),
        ], {1}), "",
        f"Session attribution: {session_line}", "",
        "## Coverage", "",
        f"- {'Complete' if coverage else 'INCOMPLETE'}: {found['pending_records']:,} requests in "
        f"{found['pending_sessions']} session(s) are captured here but not exported yet.",
        f"- Store: {found['store_status']}"
        + ("" if found["store"] else " (`ledger.store` is unset; cloud sessions are not covered)") + ".", "",
        "## Tables", "",
        "- [tasks.md](tasks.md), [tasks.csv](tasks.csv): one row per task",
        "- [days.md](days.md), [days.csv](days.csv): one row per day",
        "- [models.md](models.md), [models.csv](models.csv): one row per model",
        "- [agents.md](agents.md), [agents.csv](agents.csv): one row per role, agent type and model",
        "- [sessions.csv](sessions.csv): one row per session", ""]
    return "\n".join(lines)


def render(data: dict[str, Any], found: dict[str, Any], args: Any, label: str, gap_minutes: int, pulls: dict | None,
           sessions: Any) -> dict[str, str]:
    intro = [f"Period {args.since} .. {args.until} (days in {label}). Active time: gap {gap_minutes} minutes. "
             "Cost is list prices applied to recorded tokens; `unpriced` requests are counted, not added."]
    files = {"README.md": readme(data, found, args, label, gap_minutes, pulls, sessions)}
    csv_headers, csv_rows, md_headers, md_rows = tasks_tables(data)
    files["tasks.csv"] = csv_text(csv_headers, csv_rows)
    files["tasks.md"] = markdown_file("Tasks", intro + ["Sorted by cost."], md_headers, md_rows, "tasks.csv", {4, 5})
    csv_headers, csv_rows, md_headers, md_rows = days_tables(data)
    files["days.csv"] = csv_text(csv_headers, csv_rows)
    files["days.md"] = markdown_file("Days", intro + ["Oldest first."], md_headers, md_rows, "days.csv", {1}, keep_last=True)
    csv_headers, csv_rows, md_headers, md_rows = models_tables(data)
    files["models.csv"] = csv_text(csv_headers, csv_rows)
    files["models.md"] = markdown_file("Models", intro + ["Sorted by cost. Tokens are summed over the requests that report them."],
                                       md_headers, md_rows, "models.csv", {1, 3, 4, 5, 6, 7, 8})
    csv_headers, csv_rows, md_headers, md_rows = agents_tables(data)
    files["agents.csv"] = csv_text(csv_headers, csv_rows)
    files["agents.md"] = markdown_file("Agents", intro + AGENTS_NOTE, md_headers, md_rows, "agents.csv",
                                       {3, 4, 6, 7, 8})
    files["sessions.csv"] = sessions_csv(data)
    return files


# ---------------------------------------------------------------- command

def write_files(out: Path, files: dict[str, str]) -> None:
    """Replace the generated files under `out`, and only those: nothing else in it is touched, and
    nothing is written outside it (a file is written to a temporary name beside its target and
    renamed over it, so a link at the target is replaced, not followed)."""
    if out.exists() and not out.is_dir():
        raise LedgerError(f"--out is not a directory: {out}")
    try:
        out.mkdir(parents=True, exist_ok=True)
        for name in GENERATED:
            target = out / name
            temporary = out / f".{name}.{os.getpid()}.tmp"
            try:
                temporary.write_bytes(files[name].encode("utf-8"))
                os.replace(temporary, target)
            finally:
                if temporary.exists():
                    temporary.unlink()
    except OSError as error:
        raise LedgerError(f"cannot write under {out}: {type(error).__name__}") from error


def views_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="plumb-ledger views",
        description="Write time, cost and model per task as Markdown and CSV tables under --out: README.md, "
                    "tasks, days, models and agents (.md and .csv) and sessions.csv. Reads the local records and the "
                    "store like `report`. Writes nothing outside --out and never pushes.")
    add_source_arguments(parser)
    for action in parser._actions:   # views has its own default for the cache (below)
        if "--store-cache" in action.option_strings:
            action.help = ("the cache repository for the store's refs (default: a temporary directory, removed "
                           "when the command ends; nothing is written beside the local records)")
    parser.add_argument("--out", required=True, metavar="DIR", help="the directory the tables are written to (created if missing); only the generated files in it are replaced")
    parser.add_argument("--base-branch", action="append", default=[], metavar="NAME",
                        help="a branch that is a base branch in every repository (repeatable). The README shows the cost "
                             "spent on base branches apart from the cost on other branches; with --prs the branches the "
                             "pull requests target are base branches of their repository without being named")
    parser.add_argument("--gap-minutes", type=int, default=DEFAULT_GAP_MINUTES, metavar="N",
                        help=f"two requests of one session at most this far apart are one stretch of work (default {DEFAULT_GAP_MINUTES})")
    return parser


def cmd_views(argv: list[str]) -> int:
    args = views_parser().parse_args(argv)
    if args.gap_minutes < 1:
        raise LedgerError("--gap-minutes must be at least 1")
    tz_name = args.timezone or contract_timezone()
    start, end, label = day_range(args.since, args.until, tz_name)
    zone, _ = zone_for(tz_name)
    now = parse_time(args.now) if args.now else datetime.now(timezone.utc)
    versions = load_prices(Path(args.prices))
    with tempfile.TemporaryDirectory(prefix="plumb-ledger-views-") as scratch:
        # The store's refs are fetched into a cache repository. `report` keeps it beside the local
        # records; `views` writes only under --out, and a cache under --out would be committed with the
        # tables, so it lives in a scratch directory that is removed on exit, unless --store-cache names one.
        if not args.store_cache:
            args.store_cache = str(Path(scratch) / "store-cache.git")
        found = gather(args, start, end)
    pulls = load_prs(args.prs) if args.prs else None
    sessions = session_map(args.changes) if args.changes else None
    scope_period(found, args.repo, pulls, sessions, now)
    first, last = parse_day(args.since), parse_day(args.until)
    days = [first + timedelta(days=n) for n in range((last - first).days + 1)]
    data = build(found, pulls, sessions, versions, now, timedelta(minutes=args.gap_minutes), zone, days,
                 args.base_branch)
    files = render(data, found, args, label, args.gap_minutes, pulls, sessions)
    write_files(Path(args.out).expanduser(), files)
    print(f"views: {data['total'].requests} requests, {len(data['tasks'])} tasks, {len(files)} files -> {args.out}")
    return 0
