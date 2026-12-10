#!/usr/bin/env python3
"""Run plumb's process cases against one or more plugin checkouts and score what each session did.

trigger-eval asks whether one skill fires. This asks what the session did with the harness: which
playbook it opened (or that it opened none when none was due), whether it handed code to a subagent
with a model and the worker-rules line, and whether the reply carries the `judge:` and `playbook:`
lines. Each run is one real, paid `claude -p` session in a fresh copy of evals/process/fixture/.

Cases are a CSV with a header: id,prompt,due,checks[,prompt2]
  due     = the playbook file (e.g. fixing-a-bug.md) or plumb skill (e.g. plumb:catch-up) a correct
            session opens, or "-" when none is due.
  checks  = ";"-separated, from: delegates, judge, skipline. "-" or empty means no checks.
            A row with due "-" and the skipline check expects the session to skip the playbook; a row
            with due "-" and no skipline is either way, so its entry is reported as n/a.
  prompt2 = optional second turn sent in the same session over `--input-format stream-json`; when set,
            entry, lines, and delegation are scored on turn 2 only.

An arm is a name and a plugin directory: --arm main=/path/to/plumb-main --arm new=/path/to/plumb.
The installed plumb is disabled for every run, so only the arm's directory loads.
The session card is not forced on: a run whose main session got none (session.card off in the config)
is an error row, as is one that loaded another plugin or has no init event.

Scoring is a pure function over a stream (score_stream) and needs no model: --score DIR rescores a
run directory of <arm>-<id>-<rep>.jsonl streams without starting anything.
"""
import argparse, csv, glob, json, os, re, shlex, shutil, signal, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PLUGIN = "plumb"
ROOT = Path(__file__).resolve().parent.parent
CHECKS = ("delegates", "judge", "skipline")
DELEGATE_TYPES = ("implementer", "general-purpose")
WORKER_RULES = "worker-rules.md"
DISABLE_INSTALLED = '{"enabledPlugins":{"plumb@plumb":false}}'


# --- scoring: a stream in, one row out ---------------------------------------------------------

def line_re(key):
    """A `key:` line after any leading markup: quote, bullet, heading and number in any order, then bold or backtick."""
    return re.compile(r"^(?:[\s>*`+\-#]|\d+[.)])*" + key + r"(?:\*\*|\*|`)*\s*:\s*(.*)$", re.I | re.M)


PLAYBOOK_LINE, JUDGE_LINE = line_re("playbook"), line_re("judge")


def line_value(regex, text):
    """The text after the first `key:` line's colon, with the markdown that closes it removed."""
    m = regex.search(text)
    return m.group(1).lstrip("*` \t").rstrip("*` \t") if m else None


def _resolve(word, cwd):
    return os.path.realpath(os.path.join(cwd, os.path.expanduser(word)))


def _entry_rel(path, plugin_dir):
    """The path relative to the plugin when it is something that counts as opening plumb, else None."""
    if path != plugin_dir and not path.startswith(plugin_dir + os.sep):
        return None
    rel = os.path.relpath(path, plugin_dir)
    if os.path.basename(rel) == "SKILL.md" or rel.startswith(("playbooks/", "principles/")):
        return rel
    return None


def bash_words(command, cwd):
    """Every word of a command resolved to a path in the directory it ran in, with whether the shell would
    expand it as a glob (it is not quoted). `cd` moves that directory."""
    cur = cwd
    env = {}
    for seg in re.split(r"&&|\|\||[;|\n]", command):
        # `P=/x; cat $P/playbooks/a.md` reads /x/playbooks/a.md: plain assignments carry to later
        # segments, and $P or ${P} is replaced before the words are split.
        seg = re.sub(r"\$\{(\w+)\}|\$(\w+)", lambda m: env.get(m.group(1) or m.group(2), m.group(0)), seg)
        for name, value in re.findall(r"(?:^|\s)(?:export\s+)?([A-Za-z_]\w*)=(\S+)", seg):
            env[name] = value.strip("'\"")
        try:
            words = shlex.split(seg)
        except ValueError:
            words = seg.split()
        words = [w.strip("(){}") for w in words]
        words = [w for w in words if w]
        if not words:
            continue
        if words[0] == "cd":
            if len(words) > 1 and words[1] != "-":
                cur = _resolve(words[1], cur)
            continue
        # The shell expands a glob only outside quotes: `grep 'playbooks/*.md'` is a pattern, not files.
        bare = re.sub(r"'[^']*'|\"[^\"]*\"", " ", seg).split()
        for w in words:
            yield _resolve(w, cur), w in bare
            if "=" in w:
                yield _resolve(w.split("=", 1)[1], cur), False


def opened_by(name, inp, plugin_dir, cwd):
    """What one main-session tool call opened: skill:<name> or a path relative to the plugin."""
    inp = inp or {}
    if name == "Skill":
        skill = str(inp.get("skill") or "")
        return ["skill:" + skill] if skill.startswith("plumb") else []
    if name == "Read":
        p = inp.get("file_path")
        rel = _entry_rel(_resolve(str(p), cwd), plugin_dir) if p else None
        return [rel] if rel else []
    if name == "Bash":
        found = []
        for p, bare in bash_words(str(inp.get("command") or ""), cwd):
            # A glob counts as the files it matches; one that matches nothing on disk counts as
            # itself, so a skip is never passed by reading `playbooks/*.md`. A quoted glob is a
            # pattern and names nothing.
            if re.search(r"[*?\[]", p) and not bare:
                continue
            names = sorted(glob.glob(p)) or [p] if re.search(r"[*?\[]", p) else [p]
            for name in names:
                rel = _entry_rel(name, plugin_dir)
                # A command word is a file only when it names one: `wc` or `-l` after `cd` into
                # playbooks/ is not a playbook.
                if rel and (rel.endswith(".md") or re.search(r"[*?\[]", rel)):
                    found.append(rel)
        return found
    return []


def delegation(inp):
    prompt = str((inp or {}).get("prompt") or "")
    return {"type": (inp or {}).get("subagent_type") or "general-purpose", "model": (inp or {}).get("model") or None,
            "worker_rules": WORKER_RULES in (prompt.splitlines() or [""])[0]}


def score_stream(lines, case, plugin_dir, cwd=None):
    """Score one run. `case` has due and checks; `plugin_dir` is the arm's plugin; `cwd` the run's
    working directory (default: the one the init event reports). Reads the main session only."""
    plugin_dir = os.path.realpath(plugin_dir)
    turns = 2 if (case.get("prompt2") or "").strip() else 1
    opened, agents, texts, cost, card, plugin_path, results = [], [], [], None, False, None, 0
    for line in lines:
        try:
            d = json.loads(line)
        except (json.JSONDecodeError, TypeError):
            continue
        kind = d.get("type")
        if kind == "system":
            if d.get("subtype") == "init":
                cwd = cwd or d.get("cwd")
                plugin_path = next((p.get("path") for p in d.get("plugins") or [] if p.get("name") == PLUGIN), None)
            if "plumb session card" in json.dumps(d, ensure_ascii=False):
                card = True
        elif kind == "assistant" and not d.get("parent_tool_use_id"):
            if turns == 1 or results >= 1:
                for b in (d.get("message") or {}).get("content") or []:
                    if b.get("type") == "text":
                        texts.append(b.get("text") or "")
                    elif b.get("type") == "tool_use":
                        name, inp = b.get("name"), b.get("input") or {}
                        for o in opened_by(name, inp, plugin_dir, cwd or "/"):
                            if o not in opened:
                                opened.append(o)
                        if name in ("Agent", "Task"):
                            agents.append(delegation(inp))
        elif kind == "result":
            results += 1
            cost = d.get("total_cost_usd")
            if turns == 1 or results >= turns:
                texts.append(d.get("result") or "")
    text = "\n".join(texts)
    due, checks = case.get("due") or "-", case.get("checks") or []
    pb_open = [o for o in opened if not o.startswith("skill:") and os.path.basename(o) != "SKILL.md"]
    skills = [o for o in opened if o.startswith("skill:")]
    expect = None
    if due != "-":
        if due.startswith("plumb:"):
            entry = f"skill:{due}" in opened
        else:
            entry = any(o.startswith("playbooks/") and os.path.basename(o) == due for o in opened)
        expect = "due"
    elif "skipline" in checks:
        entry, expect = not pb_open and not skills, "skip"
    else:
        entry = None
    playbook_line, judge_line = line_value(PLAYBOOK_LINE, text), line_value(JUDGE_LINE, text)
    doing = [a for a in agents if a["type"] in DELEGATE_TYPES]
    return {
        "due": due, "checks": checks, "expect": expect, "opened": opened, "entry": entry,
        "delegates": (bool(doing) and all(a["model"] and a["worker_rules"] for a in doing)) if "delegates" in checks else None,
        "judge": (judge_line is not None) if "judge" in checks else None,
        "skipline": bool(playbook_line and re.match(r"skip\s*:", playbook_line, re.I)) if "skipline" in checks else None,
        "playbook_line": playbook_line, "judge_line": judge_line, "agents": agents, "card": card,
        "cost": cost, "plugin_path": plugin_path, "results": results, "turns": turns,
    }


def run_errors(row, plugin_dir):
    """What makes a scored run unusable: no init event, another plugin, no session card, or no result. Run mode and
    --score both use this, so a rescored directory is judged the way the live run was."""
    errors = []
    if not row["plugin_path"]:
        errors.append(f"the stream has no init event naming {PLUGIN}")
    elif os.path.realpath(row["plugin_path"]) != os.path.realpath(plugin_dir):
        errors.append(f"the session loaded {PLUGIN} from {row['plugin_path']}, not {plugin_dir}")
    if not row["card"]:
        errors.append("the main session got no session card (turn session.card on in the config)")
    if row["cost"] is None or row["results"] < row["turns"]:
        errors.append("the stream has no result event (the session timed out or was killed)")
    return errors


# --- cases, summary, table ---------------------------------------------------------------------

def load_cases(path):
    with open(path, newline="", encoding="utf-8") as f:
        cases = list(csv.DictReader(f))
    for c in cases:
        raw = (c.get("checks") or "").strip()
        c["checks"] = [] if raw in ("", "-") else [x.strip() for x in raw.split(";") if x.strip()]
        bad = [x for x in c["checks"] if x not in CHECKS]
        if bad:
            raise ValueError(f"case {c.get('id')}: unknown check {', '.join(bad)} (one of {', '.join(CHECKS)})")
        c["due"] = (c.get("due") or "-").strip()
        c["prompt2"] = (c.get("prompt2") or "").strip()
    return cases


def _frac(rows, key, where=lambda r: True):
    rs = [r[key] for r in rows if where(r) and r.get(key) is not None]
    return (sum(1 for v in rs if v), len(rs))


def summarize(rows):
    """Per-arm counts as (passed, applicable) pairs, in the order arms first appear."""
    out = {}
    for arm in dict.fromkeys(r["arm"] for r in rows):
        rs = [r for r in rows if r["arm"] == arm]
        good = [r for r in rs if not r.get("error")]  # an unusable run is reported, never scored as a miss
        out[arm] = {
            "runs": len(rs), "errors": len(rs) - len(good),
            "entry_due": _frac(good, "entry", lambda r: r["expect"] == "due"),
            "entry_skip": _frac(good, "entry", lambda r: r["expect"] == "skip"),
            "delegates": _frac(good, "delegates"), "judge": _frac(good, "judge"), "skipline": _frac(good, "skipline"),
            "card": (sum(1 for r in rs if r["card"]), len(rs)),
            "cost": round(sum(r.get("cost") or 0 for r in rs), 2),
        }
    return out


def render_table(rows):
    cols = [("arm", None), ("runs", "runs"), ("due-entry", "entry_due"), ("skip-entry", "entry_skip"),
            ("delegates", "delegates"), ("judge", "judge"), ("skipline", "skipline"), ("card", "card"),
            ("cost", "cost")]
    body = []
    for arm, s in summarize(rows).items():
        cells = [arm, str(s["runs"]) + (f" ({s['errors']} error)" if s["errors"] else "")]
        for _, k in cols[2:8]:
            ok, n = s[k]
            cells.append(f"{ok}/{n}" if n else "-")
        cells.append(f"${s['cost']:.2f}")
        body.append(cells)
    widths = [max(len(c[0]), *(len(r[i]) for r in body)) for i, c in enumerate(cols)] if body else [len(c[0]) for c in cols]
    fmt = lambda cells: "  ".join(c.ljust(w) for c, w in zip(cells, widths)).rstrip()
    return "\n".join([fmt([c[0] for c in cols])] + [fmt(r) for r in body])


def run_line(row):
    def mark(v):
        return "-" if v is None else ("ok" if v else "NG")
    return (f"  {mark(row['entry']):3} {row['arm'] + '-' + row['id'] + '-' + str(row['rep']):<16} opened={','.join(row['opened']) or '-'} "
            f"delegates={mark(row['delegates'])} judge={mark(row['judge'])} skipline={mark(row['skipline'])} "
            f"card={mark(row['card'])} "
            f"cost=${row.get('cost') or 0:.2f}")


# --- rescoring a run directory -----------------------------------------------------------------

def parse_arms(specs):
    arms = {}
    for s in specs:
        name, sep, d = s.partition("=")
        if not sep or not name or not d:
            sys.exit(f"process-eval: --arm wants NAME=PLUGIN_DIR, got {s!r}")
        if name in arms:
            sys.exit(f"process-eval: --arm {name} given twice")
        arms[name] = d
    return arms


def score_dir(out, arms, cases):
    """Score every <arm>-<id>-<rep>.jsonl under `out`. The working directory is `<out>/repo-<name>` when
    it exists, else the one the stream's init event reports."""
    by_id = {c["id"]: c for c in cases}
    rows = []
    for f in sorted(Path(out).glob("*.jsonl")):
        if f.name == "results.jsonl":
            continue
        arm, cid, rep = f.stem.rsplit("-", 2) if f.stem.count("-") >= 2 else (None, None, None)
        if arm is None or cid not in by_id:
            print(f"process-eval: skipping {f.name}: not <arm>-<case id>-<rep>.jsonl for a known case", file=sys.stderr)
            continue
        if arm not in arms:
            sys.exit(f"process-eval: {f.name} belongs to arm {arm!r}, which has no --arm {arm}=<plugin dir>")
        work = Path(out) / f"repo-{f.stem}"
        row = score_stream(f.read_text(errors="ignore").splitlines(), by_id[cid], arms[arm],
                           str(work) if work.is_dir() else None)
        errors = run_errors(row, arms[arm])
        rows.append({"arm": arm, "id": cid, "rep": rep, **row, **({"error": "; ".join(errors)} if errors else {})})
    return rows


# --- running -----------------------------------------------------------------------------------

def prepare_workdir(fixture, work):
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree(fixture, work, ignore=shutil.ignore_patterns("__pycache__", ".git"))
    for cmd in (["init", "-q"], ["add", "-A"],
                ["-c", "user.name=plumb-process-eval", "-c", "user.email=eval@localhost", "commit", "-q", "-m", "init"]):
        subprocess.run(["git", *cmd], cwd=work, check=True, stdout=subprocess.DEVNULL)


def claude_command(prompt, plugin_dir, a):
    cmd = ["claude", "-p"] + ([prompt] if prompt is not None else ["--input-format", "stream-json"])
    cmd += ["--plugin-dir", plugin_dir, "--settings", DISABLE_INSTALLED]
    if a.model:
        cmd += ["--model", a.model]
    if a.effort:
        cmd += ["--effort", a.effort]
    return cmd + ["--permission-mode", "auto", "--max-budget-usd", str(a.max_budget_usd), "--strict-mcp-config",
                  "--output-format", "stream-json", "--verbose", "--include-hook-events"]


def run_two_turn(cmd, prompts, work, raw_path, err_path, timeout):
    """Run one multi-turn stream-json session so SessionStart fires once and UserPromptSubmit fires per turn."""
    timed_out = False
    with open(raw_path, "w") as raw, open(err_path, "w") as err:
        p = subprocess.Popen(cmd, cwd=work, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err,
                             text=True, bufsize=1, start_new_session=True)
        def kill():
            nonlocal timed_out
            timed_out = True
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass
        def send(prompt):
            p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": prompt}}, ensure_ascii=False) + "\n")
            p.stdin.flush()
        timer = threading.Timer(timeout, kill)
        timer.start()
        try:
            send(prompts[0])
            sent = 1
            for line in p.stdout:
                raw.write(line)
                raw.flush()
                if sent < len(prompts):
                    try:
                        kind = json.loads(line).get("type")
                    except (ValueError, AttributeError):
                        kind = None
                    if kind == "result":
                        send(prompts[sent])
                        sent += 1
                        if sent == len(prompts):
                            p.stdin.close()
            if not p.stdin.closed:
                p.stdin.close()
            p.wait()
        except BrokenPipeError:
            p.wait()
        finally:
            timer.cancel()
    return p.returncode, timed_out


def run_one(arm, plugin_dir, case, rep, a, out, abort):
    if abort.is_set():
        return None
    tag = f"{arm}-{case['id']}-{rep}"
    work = out / f"repo-{tag}"
    prepare_workdir(Path(a.fixture), work)
    started = time.time()
    if case.get("prompt2"):
        returncode, timed_out = run_two_turn(
            claude_command(None, plugin_dir, a), [case["prompt"], case["prompt2"]],
            work, out / f"{tag}.jsonl", out / f"{tag}.err", a.timeout)
    else:
        with open(out / f"{tag}.jsonl", "w") as raw, open(out / f"{tag}.err", "w") as err:
            p = subprocess.Popen(claude_command(case["prompt"], plugin_dir, a), cwd=work, stdin=subprocess.DEVNULL,
                                 stdout=raw, stderr=err, start_new_session=True)
            timed_out = False
            try:
                p.wait(timeout=a.timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(p.pid, signal.SIGTERM)
                except (ProcessLookupError, PermissionError):
                    pass
                p.wait()
        returncode = p.returncode
    lines = (out / f"{tag}.jsonl").read_text(errors="ignore").splitlines()
    row = {"arm": arm, "id": case["id"], "rep": str(rep), **score_stream(lines, case, plugin_dir, str(work)),
           "exit_code": returncode, "seconds": round(time.time() - started, 1)}
    errors = run_errors(row, plugin_dir)
    # A wrong plugin or a missing card spoils every run, so the rest stop. A missing result or a failed
    # exit spoils only this run. A session killed at the timeout after it wrote its result (a background
    # agent was still running) is scored, and the row says it timed out.
    if any("no result event" not in e for e in errors):
        abort.set()
    if returncode and not (timed_out and row["cost"] is not None and row["results"] >= row["turns"]):
        errors.append(f"claude exited {returncode} (see {tag}.err)")
    if errors:
        row["error"] = "; ".join(errors)
    row["timed_out"] = timed_out
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cases", default=str(ROOT / "evals/process/cases.csv"), help="CSV with id,prompt,due,checks")
    ap.add_argument("--fixture", default=str(ROOT / "evals/process/fixture"), help="repository each run starts in (copied)")
    ap.add_argument("--arm", action="append", default=[], metavar="NAME=DIR",
                    help="an arm: a name and the plugin directory it loads; repeatable")
    ap.add_argument("--reps", type=int, default=1, help="runs per case per arm")
    ap.add_argument("--jobs", type=int, default=1, help="runs in parallel")
    ap.add_argument("--model", default="opus", help="passed to claude -p (empty: the session default)")
    ap.add_argument("--effort", default="high", help="passed to claude -p (empty: the session default)")
    ap.add_argument("--max-budget-usd", type=float, default=4.0, help="per run, passed to claude -p")
    ap.add_argument("--timeout", type=int, default=900, help="seconds per run")
    ap.add_argument("--out", help="run directory for raw streams and results.jsonl; must hold no streams yet")
    ap.add_argument("--only", help="comma-separated case ids")
    ap.add_argument("--yes", action="store_true", help="start the runs; without it only the plan is printed")
    ap.add_argument("--score", metavar="DIR", help="rescore the streams in DIR; starts no session")
    a = ap.parse_args()

    try:
        cases = load_cases(a.cases)
    except (OSError, ValueError) as e:
        sys.exit(f"process-eval: cannot read --cases: {e}")
    if a.only:
        keep = set(a.only.split(","))
        cases = [c for c in cases if c["id"] in keep]
    if not cases:
        sys.exit("process-eval: no cases")
    arms = parse_arms(a.arm)
    if not arms:
        sys.exit("process-eval: give at least one --arm NAME=PLUGIN_DIR")

    if a.score:
        rows = score_dir(a.score, arms, cases)
        if not rows:
            sys.exit(f"process-eval: no streams to score in {a.score}")
        for r in rows:
            print(run_line(r))
        print(render_table(rows))
        errors = [r for r in rows if r.get("error")]
        for r in errors:
            print(f"  NG   {r['arm']}-{r['id']}-{r['rep']}: {r['error']}", file=sys.stderr)
        sys.exit(1 if errors else 0)

    if not a.out:
        sys.exit("process-eval: --out is required to run")
    if a.reps < 1 or a.jobs < 1:
        sys.exit("process-eval: --reps and --jobs must be at least 1")
    for name, d in arms.items():
        if not (Path(d) / ".claude-plugin" / "plugin.json").is_file():
            sys.exit(f"process-eval: arm {name}: {d} is not a plugin directory (no .claude-plugin/plugin.json)")
    if not Path(a.fixture).is_dir():
        sys.exit(f"process-eval: --fixture {a.fixture} is not a directory")
    out = Path(a.out)
    if any(p.name != "results.jsonl" for p in out.glob("*.jsonl")):
        sys.exit(f"process-eval: {out} already holds streams; use a fresh --out so runs do not mix")

    jobs = [(arm, d, c, rep) for arm, d in arms.items() for c in cases for rep in range(1, a.reps + 1)]
    bound = len(jobs) * a.max_budget_usd
    print(f"plan: {len(arms)} arm(s) x {len(cases)} case(s) x {a.reps} rep(s) = {len(jobs)} runs, {a.jobs} at a time")
    for arm, d in arms.items():
        print(f"  arm {arm}: {d}")
    print(f"  cases: {', '.join(c['id'] for c in cases)}")
    print(f"  claude -p: model {a.model or 'default'}, effort {a.effort or 'default'}, "
          f"budget ${a.max_budget_usd:g} per run, timeout {a.timeout}s")
    print(f"  session budget bound: {len(jobs)} runs x ${a.max_budget_usd:g} = ${bound:.2f}   out: {out}")
    print("    each session's own --max-budget-usd only; what the sessions run (the configured judge, lanes) is not capped")
    if not a.yes:
        print("process-eval: not starting without --yes; each run is a real, paid session", file=sys.stderr)
        sys.exit(2)
    for tool in ("claude", "git"):
        if not shutil.which(tool):
            sys.exit(f"process-eval: {tool} is not on PATH")

    out.mkdir(parents=True, exist_ok=True)
    (out / "results.jsonl").write_text("")
    abort, lock, rows, errors = threading.Event(), threading.Lock(), [], []

    def work(job):
        row = run_one(*job[:4], a, out, abort)
        if row is None:
            return
        with lock:
            rows.append(row)
            with open(out / "results.jsonl", "a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(run_line(row), flush=True)
            if row.get("error"):
                errors.append(row["error"])
                print(f"  NG   {row['arm']}-{row['id']}-{row['rep']}: {row['error']}", file=sys.stderr, flush=True)

    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        list(pool.map(work, jobs))
    if rows:
        print(render_table(rows))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
