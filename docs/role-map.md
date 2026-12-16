# Where roles run

**`~/.claude/plumb/config` decides where a role runs, not this document.**
Do not write a command name in prose. Write one and the document turns into a lie for anyone
who does not have that tool.

| Role | Key | When unset |
|---|---|---|
| Main session | — (the Claude Code you are running in) | — |
| Implementer role | `role.implementer` (a command, started in a pane through `pane.driver`); `role.implementer.model` (the `model` of the `Agent` fallback) | An `Agent` subagent that inherits the main session's model |
| Explorer role | `role.explorer.model` (a runtime-supported alias). Produces no diff. When an `Explore` call names no `model`, the PreToolUse hook (`scripts/agent-route.py`) gives it this value | Inherits the main session's model |
| Design role (`architect`) | `role.architect` in cockpit. The design playbook uses the owner's `architect` agent when defined | **The main session stands in** |
| Draft role | `role.draft` | The main session does the draft |
| Complex role | `role.complex` | The main session handles the implementation or diagnosis |
| Final role | `role.final` | The main session does the final review |
| Judge role | `role.judge` | **The main session stands in.** Say out loud that no other family's eyes are on it, and go on |
| Bulk role | `role.bulk` | The main session works through it in order |
| Driving a pane | `pane.driver` | Run it in the foreground |
| Stack operations | `stack.tool` | Drops to "Land it with bare gh" in `playbooks/landing-a-stack.md` |

How to ask:

    plumb-config role.judge ""

## How a subagent's model is decided

A subagent runs on the first of these that is set:

1. The `model` of the call that starts it.
2. The `model` in the agent's definition.
3. The environment variable `CLAUDE_CODE_SUBAGENT_MODEL`.
4. The main session's model.

The built-in `Explore` agent skips step 3: the variable does not change it, so a setup that sets only
the variable still runs `Explore` on the main session's model. That is why `role.explorer.model` is
enforced by a hook rather than by a sentence here. The hook (`scripts/agent-route.py`, a PreToolUse
hook on the `Agent` tool) adds `model` to the input of an `Explore` call that has none and, unless
`worker.rules.types` (below) or the pane route keys ([When the hook refuses an Agent
call](#when-the-hook-refuses-an-agent-call)) are set, does nothing else: other agent types, a call
that already names a model, an unset key, a value that is not an alias, or any error leave the call as
it was. Adding `model` writes no permission decision; only the pane route does, and only to refuse.
The `Agent` tool accepts only aliases for `model`, which is why the key does too.

**`worker.rules.types` is off unless it is set.** It lists subagent types, separated by commas
(`worker.rules.types = implementer, general-purpose`). For a call whose `subagent_type` is listed
exactly, the same hook puts one line first in the prompt: `Read <plugin root>/docs/worker-rules.md
first; it binds this task.` Running it twice adds nothing. That file holds the rules every
delegate shares (`docs/worker-rules.md`). It is a hook and not a sentence in a playbook because a rule
the delegate must follow cannot depend on the coordinator remembering to paste it. A missing rules
file, an unlisted type or any error leaves the prompt as it was.

**Write the line yourself; the hook is the backstop.** In auto mode a hook that changes an `Agent`
call's input leaves the call without a classifier verdict, and the call is refused until it is sent
again (measured 2026-11-26). So when the type is listed, open the prompt with
`Read <plugin root>/docs/worker-rules.md first; it binds this task.` and a blank line, where the plugin
root is the base directory the runtime gave the `plumb` skill. The hook finds the line and changes
nothing. For the same reason, give an `Explore` call its `model` (`role.explorer.model`) yourself.

To see which kind of agent ran on which model, read the agents table of `plumb-ledger views`.

**Do not switch the main session's model in the middle of a session.** The prompt cache is kept per
model, so a switch rewrites the whole context at the uncached rate. Choose the model when the
session starts, and route the work that should run on another model through the roles above.

**Unset is not a fault.** It returns empty and exits 0.
Even with the judge role unset, **the todo line for the judge role does not disappear**
(**visible skip**). Leave it there reading `skip: role.judge unset`.

## The session card

**A SessionStart hook puts one card into every main session, so the routes reach the model without
the owner typing "plumb".** `scripts/session-card.py` prints it as `additionalContext` when a
session starts, resumes, clears or compacts. It carries:

- the entry line: at the start of each task, write one visible line, `playbook: <file>` and then the
  goal and smallest change, or `playbook: skip: <reason>` only for a one-line change, non-engineering
  work, or a procedure the repository owns (a skip covers one task and never a status check, and the
  roles still apply); read a named playbook and copy its steps into the todo list (or the reply);
- the playbooks behind the router's common rows in one hop, under one directory line (a bug,
  investigation, shaping the work, refactoring, writing tests, performance, writing a plan; anything
  else goes to `SKILL.md`), the skill routes for status or next action (`plumb:catch-up`), a pull
  request, a review, a verification and a queue, and prose a person reads;
- each `role.*` route and the pane driver (not `stack.tool`), resolved from the config to where it
  runs: the command, or the exact `Agent` fields for a subagent, or "the main session stands in" for
  an unset role;
- the worker-rules line, when `worker.rules.types` is set, built from the same code as the hook's
  marker (`scripts/agent-route.py`);
- the judge line, which closes each task that changed files or handed work out, and the evidence rule.

**It is regenerated from the config each time**, so it cannot go stale and there is no second copy of
the config to keep in step. Changing the config takes effect in the next session, not the running one.

**A `UserPromptSubmit` hook (`scripts/session-card.py --remind`) adds a one-line entry reminder
on each owner prompt.** Because the session card arrives once at `SessionStart`, later
turns and sessions that open with a skip can drift into engineering work without re-entering plumb.
The reminder asks whether the prompt starts a new task or moves from a skip into engineering work,
points status or next-action requests at `plumb:catch-up`, and tells same-task continuations to
proceed. It never blocks a prompt and exits 0 on any error.

**Two switches turn both hooks off, and either prints nothing:** `session.card = off` in the config,
and `PLUMB_SESSION_CARD=off` in the environment. An error while building the card also prints nothing,
and so does a config file that exists but cannot be read (the card would show every role unset); a
missing file still gives a card. The doctor reports which state the card is in. `plumb-session-card`
prints the card for a person to read while it is on, and says which switch is off otherwise.

**A delegate skips both.** When `PLUMB_LANE` is non-empty, both `SessionStart` and `UserPromptSubmit`
print nothing in hook mode (`--text` and `--status` still read the config). The reminder also prints
nothing when the first line of the submitted prompt names `worker-rules.md` or starts with `# Lane `,
and the card's second line tells any other brief-started session to skip it.

**The card makes the model write `model` and the worker-rules line itself; the PreToolUse hook stays
the backstop.** A hook that rewrites an `Agent` input costs the call its auto-mode verdict (above), so
the card is the way to get the fields right the first time, and `scripts/agent-route.py` catches the
call that still lacks them. `plumb-prompt-weight` counts the card's bytes, and `plumb-check` caps the
card's text built from a fixture config, with the plugin root replaced by a fixed token (the real card
adds the root's length for each place the root appears).

## Where effort goes up

**Effort is a per-call setting, not a session default.** The default is medium
(**principle-spend-on-the-outcome**: output tokens are billed at a multiple of input, and
`thinking %` in `plumb-session-audit` is the term this moves). Raise it only for the roles below.

| What the role does | Effort |
|---|---|
| Extraction, classification, mechanical transformation, a bounded exploration | low |
| Implementation, investigation, a review whose target is still wide | medium (the default; do not set it) |
| Verification, arbitration, final integration, a review narrowed to a few paths | high |

Lower it and verification slips through; raise it and only the cost goes up. **Do not buy back a
target you failed to narrow with effort** — narrow first, then raise it once.

## The implementer role

The main session keeps requirements, design, ambiguous implementation, verification, arbitration and
final integration (the `high` row above). The implementer role takes a bounded brief:
implementation whose range and acceptance are already fixed. That split is what lets
`role.implementer` point at a lighter model tier than the main session; which tier fits is the
owner's call and lives in the config, not here.

Where it runs, first match wins (the hook can enforce route 1:
[When the hook refuses an Agent call](#when-the-hook-refuses-an-agent-call)):

1. `role.implementer` is set and `pane.driver` is usable (its managed-session check passes): start
   the command as an agent in a new pane through the driver, in the task's worktree, without
   taking the owner's focus. The command must start an interactive agent the driver recognizes.
   Name it as the caller says (`lane-<item>` in `plumb:lead`, otherwise `impl-<task>`) and wait on
   that name. Write the brief as a file from `skills/lead/references/lane-brief.md` and prompt the
   agent with its path; wait on the driver's agent state (never a sleep loop), then read the
   report file and review the diff in the main session.
2. Otherwise `role.bulk` where the caller names it as a fallback (`plumb:lead` does).
3. Otherwise an `Agent` subagent, with `model` set to `role.implementer.model` when that resolves. Say
   `skip: role.implementer unset — implementer runs as a subagent` (or `pane.driver unusable`)
   when the pane route was not taken.

In every route:

- **A report without check output is not done.** The report carries each check it ran with its exit
  status. A missing or failed-to-start check sends the task back, and that counts as a rework round
  (`playbooks/running-a-plan.md`, step 5: the main session still does not write the fix).
- **Ambiguity comes back, it is not decided in the pane.** The brief tells the implementer to stop
  and report when the range or acceptance is unclear, or when the same check fails twice for the
  same reason. The main session decides and rewrites the brief, or stands up a different role; it
  does not resend the same brief.
- **One writer per file.** Parallel implementers get one worktree each (`playbooks/fan-out.md`,
  step 1 for the shared-write inventory).
- A configured key chooses where the implementer runs. It does not authorize starting one: the
  playbook that calls for the implementer role does, as it does for an `Agent` subagent.

### When the hook refuses an Agent call

**Off unless `pane.route.types` and `pane.session.env` are set.** Route 1 above is prose, and prose
does not stop a subagent from being started instead. With these keys the PreToolUse hook on the
`Agent` tool (`scripts/agent-route.py`) refuses such a call and says how to start the lane.

| Key | What it holds |
|---|---|
| `pane.route.types` | `Agent` subagent type names, separated by commas, matched exactly (read like `worker.rules.types`) |
| `pane.session.env` | The **name** of an environment variable the driver sets inside a session it manages (the managed-session marker of "Observable terminal execution") |
| `pane.launch` | One line: how to start `role.implementer` as a lane through the driver. Printed verbatim, placeholders included. Unset: the refusal names the `role.implementer` command instead |
| `pane.wait` | One line: how to wait on lanes. Printed verbatim. Unset: the refusal says nothing about waiting |

    pane.route.types = implementer, general-purpose
    pane.session.env = PANE_DRIVER_SESSION
    pane.launch      = pane-driver start --env PLUMB_LANE=1 -- <implementer command> <brief path>
    pane.wait        = pane-driver wait <lane name>

The hook refuses the call only when all six hold:

1. `subagent_type` is listed in `pane.route.types`.
2. `prompt` is a string.
3. `pane.driver` and `role.implementer` are both set.
4. `pane.session.env` is set, and the variable it names is non-empty in the hook's environment.
   Outside a managed session the subagent route stays open.
5. `PLUMB_LANE` is unset or empty. **Have the launch command set it in the lane** (`PLUMB_LANE=1`),
   so that a lane's own subagents are not rerouted.
6. No line of the prompt reads `pane: skip: <reason>` (at the start of the line, leading spaces or
   tabs allowed, with a reason). **This is the visible skip**: use it when the owner asked for a
   subagent, or the work is short and read-only, and say the skip in the reply. The hook does not
   parse Markdown, so such a line inside a fenced or indented example in the prompt counts as a skip
   too.

A refused call gets neither the `Explore` model nor the worker-rules line, since it does not run.
When any of the six fails, the hook treats the call as it does without these keys: a call that
carries the skip line still gets the `Explore` model and the worker-rules line where they apply. Any
error leaves the call as it was.

## The design role

The design role takes a design question the main session has already framed. It does not explore
the codebase on its own.

- **Hand it** a summary of the facts and the `path:line` each one rests on. It may read whatever it
  needs to refute that summary, and no more: widening the search is the explorer's job.
- **It returns** the option it recommends and the alternatives, then the premises it checked and the
  premises it did not. The main session decides and integrates; an unchecked premise is verified
  there before the design relies on it.
- Where it runs: an agent named `architect` in the owner's agents when there is one (its model is set
  in that definition, not in this repository), otherwise the main session does it, and says so.

## Observable terminal execution

When `pane.driver` is configured, use its installed instructions to run long checks, builds, and
investigation sweeps in a visible pane. Keep the caller's working directory and preserve the user's
focus. Record the returned pane ID, log path, and command exit status; a visible process or a completed
wait is not evidence that its command passed. Preserve pipeline failures when capturing logs with
`tee`. Reuse only panes created for this task and never close another session's pane.

If the driver requires a managed-session marker, check it before controlling panes. From outside that
session, use foreground execution and record the visibility limitation. Do not attach to whichever
unrelated session happens to be focused. Routing configuration selects a driver; it does not authorize
starting extra agents, publication, or other external actions.

With Rex as the driver, wait on a lane with `plumb-pane wait <block id>`, adding `--fresh` right after
sending input. Exit 10 means the agent is waiting for the owner and `msg` says what it asks (`kind`,
when present, says which sort: `permission`, `question` or `auth`); exit 11 means it reports an error,
and exit 3 that the block is closed. A state is display, not evidence: the lane's report and the ledger
stay the record. Rex has a label and no alert (below): the label is `rex block rename <block id>
"<item>: <state>"`; an agent waiting on the owner already shows `blocked` in Rex, and the reply carries
the ask.

### Labels and alerts, when the driver has them

A driver's installed instructions may offer two more things. Use each one only where the
instructions describe it; a driver without them changes nothing in any playbook.

- **A label on a pane**: short text shown beside the pane's agent that changes neither its state nor
  any wait. When a playbook writes a ledger row for work running in a pane, put the same state on
  that pane's label each time the row changes, so the owner can read where it stands without opening
  the ledger. A label is display, never evidence: the ledger and the report file are the record.
- **An alert to the owner**: when something goes up to the owner, raise it as well as writing it in
  the reply. Only for what the owner must decide or do, never for a finished step. An alert the
  driver says was not shown is not retried; the reply is still the record.

## Cockpit routing and briefs

The user-invoked `plumb:cockpit` skill uses the launch command prefixes in the same personal
config. Its [kind table](../skills/cockpit/references/kinds.tsv) supplies the preferred and
baseline roles. `route.<kind>` overrides the preferred role and `route.<kind>.baseline` overrides
the baseline. An unset launch command means the main session does the work. `plumb-route resolve`
shows the selected role, command and reason.

`cockpit.demote_after` defaults to 2 consecutive misses for the preferred role. A hit clears an
unfinished streak. An inconclusive verdict leaves it as it was. The threshold at adjudication
applies to that verdict. A demoted route uses the baseline until the owner runs
`plumb-lane route-reset KIND`. The log retains route history across runs and linked worktrees.
Separate Git repositories have separate cockpit stores, including under a shared artifact root.

**Work goes up to a stronger tier in two cases only**: the owner names it, or the same brief has
failed twice at the same check on the configured tier. Say which of the two it was, and record it.

A brief spec is JSON. Paths in `allow_paths` are literal and repository-relative. A trailing
slash allows everything under that directory. Use an empty list for read-only kinds. Put the lane
report outside the worktree to keep it out of the collection inventory. Use the same spec file
for `plumb-brief new` and `plumb-lane add`. A registered brief is immutable. Generate changed
contents with `new --rev REV` and register them with `add --rev REV` when the lane has no active
attempt. After a plugin move, `plumb-brief refresh --run RUN --lane LANE --rev REV` updates the
worker instructions path in a new revision for registration. Run, lane, revision and lock names
use ASCII letters, digits, underscores and hyphens. Letters are stored in lowercase.

```json
{
  "title": "Transcribe a parser case",
  "kind": "test-transcription",
  "allow_paths": ["tests/"],
  "material": "The fixture covers an empty record.",
  "do_not_touch": ["Parser implementation"],
  "acceptance": [
    {"id": "empty-record", "description": "The empty record case passes", "check": "python3 -m unittest tests.test_parser"}
  ],
  "report_path": "/tmp/parser-lane.md",
  "forbidden_means": ["Shared database"],
  "locks": ["local-test-runner"]
}
```

The optional `locks` list declares resources a lane holds until adjudication or abandonment.
These resources are shared across runs of this repository. Use `plumb-lane abandon --attempt A
--reason REASON` to release them when an attempt cannot finish. Add `--miss` to count the
abandonment as a route miss. Pass a stable `--event-id` to retrieve the original response on retry.

Keep the same `--work` identifier across lanes or attempts on the same work in a run. Use
`--worktree` and `--base` on `start` to pin the lane checkout and comparison base. Start and
collect require the original base to be an ancestor of the checkout's HEAD. Collection compares
the start and current inventories of untracked files, including ignored paths, and excludes
cockpit artifacts. An out-of-range collection records one miss in its collection event.

Pass the attempt number and head from `collect` as `--attempt` and `--head` to `observe` and
`adjudicate`. Record passes on that attempt before closing it, including manual acceptance items.
A failing observation without a cause can be classified by recording that failed item again
with `--cause`. Use `plumb-lane status` to read and repair the replayed table even when a lane is held.

## Effort budget

Set `effort.budget` in the existing role configuration. Leave it unset for the runtime defaults.
For a role whose effort can be selected, start with the role's normal level on the ladder
low, medium, high, xhigh. Large keeps it, medium moves down one step and small moves down two,
with a floor of low. Preserve an explicit owner choice, fixed agent definition or command.
If a level is unavailable, use the nearest supported level below it and report the actual level.
If none fits, keep the runtime setting and say so. This is guidance for selectable roles, not
a billing cap. Never lower the required checks or remove a verification step to meet it.

The Codex card uses the native roles from [the adapter](openai-runtime.md). It does not
read the Claude implementer or explorer settings. An explicit `PLUMB_RUNTIME=claude` or
`PLUMB_RUNTIME=codex` takes priority over the plugin cache location, then CODEX_THREAD_ID.
